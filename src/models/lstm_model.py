import torch
import torch.nn as nn


class LSTMTimeSeriesModel(nn.Module):
    def __init__(self, in_features, out_steps, hidden_size=128, num_layers=2, dropout=0.3, bidirectional=True):
        super().__init__()
        self.out_steps = out_steps
        self.hidden_size = hidden_size
        self.num_directions = 2 if bidirectional else 1
        
        self.input_proj = nn.Sequential(
            nn.Linear(in_features, hidden_size),
            nn.LayerNorm(hidden_size),
            nn.GELU(),
            nn.Dropout(dropout)
        )
        
        self.encoder = nn.LSTM(
            hidden_size, hidden_size, num_layers=num_layers,
            batch_first=True, bidirectional=bidirectional, dropout=dropout if num_layers > 1 else 0
        )
        
        self.attention = nn.MultiheadAttention(
            hidden_size * self.num_directions, num_heads=4, dropout=dropout, batch_first=True
        )
        
        self.decoder_cell = nn.LSTMCell(
            1, hidden_size * self.num_directions
        )
        
        self.time_embed = nn.Embedding(out_steps, hidden_size * self.num_directions)
        
        self.output_proj = nn.Sequential(
            nn.Linear(hidden_size * self.num_directions, hidden_size),
            nn.LayerNorm(hidden_size),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size, 1)
        )

    def forward(self, x):
        B, T_in, N, F = x.shape
        x = x.permute(0, 2, 1, 3).reshape(B * N, T_in, F)
        
        x = self.input_proj(x)
        
        _, (h_n, c_n) = self.lstm_encoder(x)
        h = h_n[-1]
        c = c_n[-1]
        
        attn_out, _ = self.attention(h.unsqueeze(1), h.unsqueeze(1), h.unsqueeze(1))
        h = h + attn_out.squeeze(1)
        
        prev = torch.zeros(B * N, 1, device=x.device)
        outputs = []
        
        for step in range(self.out_steps):
            decoder_input = self.decoder_cell(prev, (h, c))
            h, c = decoder_input, c
            
            time_emb = self.time_embed(torch.tensor(step, device=x.device)).unsqueeze(0).expand(B * N, -1)
            combined = h + time_emb
            pred = self.output_proj(combined)
            outputs.append(pred)
            prev = pred
        
        pred_all = torch.stack(outputs, dim=1)
        pred_all = pred_all.reshape(B, N, self.out_steps, 1).permute(0, 2, 1, 3)
        return pred_all
    
    @property
    def lstm_encoder(self):
        return self.encoder
