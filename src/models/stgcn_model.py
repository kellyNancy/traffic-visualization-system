import torch
import torch.nn as nn
import torch.nn.functional as F
from config import NORM_ADJ, STGCN_CONFIG, DEVICE, N_NODES


class GraphConv(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.weight = nn.Parameter(torch.FloatTensor(in_channels, out_channels))
        self.bias = nn.Parameter(torch.FloatTensor(out_channels))
        self.reset_parameters()

    def reset_parameters(self):
        nn.init.xavier_uniform_(self.weight)
        nn.init.zeros_(self.bias)

    def forward(self, x, adj):
        if x.dim() == 4:
            B, T, N, F = x.shape
            x = x.permute(0, 2, 1, 3).reshape(B * N, T, F)
            out = torch.einsum('btf,fg->btg', x, self.weight)
            out = out.reshape(B, N, T, -1).permute(0, 2, 1, 3)
        else:
            out = torch.einsum('bnf,fg->bng', x, self.weight)

        if out.dim() == 4:
            out = torch.einsum('ij,btjf->btif', adj, out)
        else:
            out = torch.einsum('ij,bnf->bnf', adj, out)

        return out + self.bias


class TemporalConv(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size=3):
        super().__init__()
        padding = (kernel_size - 1) // 2
        self.conv = nn.Conv2d(in_channels, out_channels, kernel_size=(1, kernel_size), padding=(0, padding))
        self.bn = nn.BatchNorm2d(out_channels)

    def forward(self, x):
        x = x.permute(0, 3, 2, 1)
        out = self.conv(x)
        out = self.bn(out)
        out = F.relu(out)
        return out.permute(0, 3, 2, 1)


class SpatioTemporalAttention(nn.Module):
    def __init__(self, channels, num_nodes):
        super().__init__()
        self.num_nodes = num_nodes
        self.query = nn.Linear(channels, channels)
        self.key = nn.Linear(channels, channels)
        self.value = nn.Linear(channels, channels)

    def forward(self, x):
        B, T, N, C = x.shape
        x_flat = x.permute(0, 2, 1, 3).reshape(B * N, T, C)
        
        q = self.query(x_flat)
        k = self.key(x_flat)
        v = self.value(x_flat)
        
        scores = torch.bmm(q, k.transpose(1, 2)) / (C ** 0.5)
        attn = F.softmax(scores, dim=-1)
        
        out = torch.bmm(attn, v)
        out = out.reshape(B, N, T, C).permute(0, 2, 1, 3)
        return out


class SpatioTemporalBlock(nn.Module):
    def __init__(self, in_channels, out_channels, t_kernel_size, adj, num_nodes, use_attention=True):
        super().__init__()
        self.tconv1 = TemporalConv(in_channels, out_channels, t_kernel_size)
        self.use_attention = use_attention
        if use_attention:
            self.attention = SpatioTemporalAttention(out_channels, num_nodes)
        self.graph_conv = GraphConv(out_channels, out_channels)
        self.tconv2 = TemporalConv(out_channels, out_channels, t_kernel_size)
        self.residual = nn.Conv2d(in_channels, out_channels, 1) if in_channels != out_channels else None
        self.adj = adj
        self.layer_norm = nn.LayerNorm(out_channels)

    def forward(self, x):
        residual = x
        if self.residual:
            residual = self.residual(x.permute(0, 3, 2, 1)).permute(0, 2, 3, 1)
        
        out = self.tconv1(x)
        
        if self.use_attention:
            B, T, N, C = out.shape
            out = self.attention(out)
        
        out = self.graph_conv(out, self.adj)
        out = self.tconv2(out)
        
        out = out + residual
        out = out.permute(0, 2, 3, 1)
        out = self.layer_norm(out)
        out = out.permute(0, 3, 1, 2)
        
        return F.relu(out)


class STGCNModel(nn.Module):
    def __init__(self, in_features, out_steps, num_nodes=N_NODES,
                 num_blocks=2, t_kernel_size=3, num_filters=64,
                 graph_conv_type='gcn', cheb_k=2, adj=None, dropout=0.3):
        super().__init__()
        self.out_steps = out_steps
        self.num_nodes = num_nodes
        self.graph_conv_type = graph_conv_type
        self.cheb_k = cheb_k
        self.adj = adj.to(DEVICE) if adj is not None else NORM_ADJ.to(DEVICE)

        self.input_proj = nn.Sequential(
            nn.Linear(in_features, num_filters),
            nn.LayerNorm(num_filters),
            nn.GELU(),
            nn.Dropout(dropout)
        )
        
        self.blocks = nn.ModuleList([
            SpatioTemporalBlock(num_filters, num_filters, t_kernel_size, self.adj, num_nodes, use_attention=True)
            for _ in range(num_blocks)
        ])
        
        self.output_proj = nn.Sequential(
            nn.Linear(num_filters, num_filters),
            nn.LayerNorm(num_filters),
            nn.GELU(),
            nn.Dropout(dropout)
        )
        
        self.decoder_cell = nn.GRUCell(1, num_filters)
        self.time_embed = nn.Embedding(out_steps, num_filters)
        self.predictor = nn.Linear(num_filters, 1)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        B, T_in, N, F = x.shape
        x = self.input_proj(x)
        for block in self.blocks:
            x = block(x)
        h_last = x[:, -1, :, :]
        h_last = self.output_proj(h_last)
        h_last = self.dropout(h_last)

        hidden = h_last.reshape(B * N, -1)
        prev = torch.zeros(B * N, 1, device=x.device)
        outputs = []
        
        for step in range(self.out_steps):
            hidden = self.decoder_cell(prev, hidden)
            time_emb = self.time_embed(torch.tensor(step, device=x.device)).unsqueeze(0).unsqueeze(0)
            time_emb = time_emb.expand(B, N, -1).reshape(B * N, -1)
            combined = hidden + time_emb
            pred_step = self.predictor(combined).reshape(B, N, 1)
            outputs.append(pred_step)
            prev = pred_step.reshape(B * N, 1)

        return torch.stack(outputs, dim=1)
