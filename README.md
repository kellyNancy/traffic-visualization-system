# 交通拥堵预测可视化系统

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-1.9+-red.svg)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.68+-green.svg)](https://fastapi.tiangolo.com/)

基于深度学习的交通拥堵预测和可视化系统。系统提供实时预测多个路口的交通拥堵情况，并通过直观的可视化界面展示。

## 项目特点

### 🚀 高性能预测
- **LSTM 模型**：基于双向 LSTM 编码器，添加注意力机制，支持时间序列预测
- **STGCN 模型**：时空图卷积网络，结合图卷积和时间卷积处理交通数据
- **GPU 加速**：支持 CUDA 加速训练和推理

### 📊 丰富的可视化
- **交互式地图**：基于高德地图 API 展示路网
- **实时颜色变化**：道路根据拥堵等级自动变色（绿色畅通，黄色缓行，红色拥堵）
- **波浪效果**：支持道路波浪式颜色传播动画
- **多种图表**：排队长度、车流量、拥堵等级分布等统计图表

### 🔧 易于扩展
- **模块化架构**：清晰的项目结构，易于维护和扩展
- **配置灵活**：支持从配置文件加载参数
- **完整 API**：提供 RESTful API 接口

## 项目结构

```
traffic-visualization-system/
├── src/
│   ├── __init__.py
│   ├── config.py          # 配置文件
│   ├── api_server.py      # FastAPI 后端服务
│   ├── utils.py           # 工具函数
│   ├── models/            # 深度学习模型
│   │   ├── __init__.py
│   │   ├── lstm_model.py      # LSTM 模型
│   │   └── stgcn_model.py     # STGCN 模型
│   ├── data/              # 数据处理
│   │   ├── __init__.py
│   │   ├── data_loader.py    # 数据加载与预处理
│   │   └── road_network.py   # 路网数据处理
│   └── utils/             # 工具函数
│       └── __init__.py
├── frontend/               # 前端界面
│   ├── index.html
│   ├── css/
│   │   └── index.css
│   ├── js/
│   │   ├── map.js         # 地图交互
│   │   ├── charts.js      # 图表绑定
│   │   └── flexible.js    # 响应式布局
│   └── GPSdata/           # GPS 数据
│       └── Data/
│           ├── 韶州大道 东.txt
│           ├── 韶州大道 西.txt
│           ├── 马坝大道 北.txt
│           ├── 马坝大道 南.txt
│           ├── 1.txt
│           ├── 2.txt
│           ├── 立交出口1.txt
│           └── 立交出口2.txt
├── scripts/                # 训练脚本
│   └── train.py
├── tests/                  # 测试文件
├── checkpoints/            # 模型检查点
├── data/                   # 数据文件夹
├── requirements.txt        # 依赖
├── .gitignore
├── README.md
└── LICENSE
```

## 快速开始

### 环境要求

- Python 3.8+
- PyTorch 1.9+
- CUDA 11+（可选，GPU 加速）

### 安装步骤

1. **克隆项目**

```bash
git clone <repository-url>
cd traffic-visualization-system
```

2. **创建虚拟环境**

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

3. **安装依赖**

```bash
pip install -r requirements.txt
```

4. **准备数据**

将交通数据文件放置在项目根目录：
- `intersection_traffic_data_calibrated_v2.csv` - 交通数据
- GPS 数据已内置于 `frontend/GPSdata/Data/` 目录

5. **训练模型**（可选）

```bash
# LSTM 模型
python scripts/train.py --model LSTMTimeSeriesModel --epochs 100 --batch_size 16

# STGCN 模型
python scripts/train.py --model STGCNModel --epochs 100 --batch_size 16
```

6. **启动后端服务**

```bash
cd traffic-visualization-system
uvicorn src.api_server:app --host 0.0.0.0 --port 8000 --reload
```

7. **访问系统**

打开浏览器访问 http://localhost:8000

## 使用说明

### 功能概览

#### 1. 路网可视化
- 地图显示韶州大道和马坝大道的实时路况
- 支持道路分段显示，每条路分为4段
- 根据拥堵等级自动变色

#### 2. 拥堵预测
- 实时显示排队长度变化曲线
- 预测未来拥堵消散时间
- 支持历史数据对比

#### 3. 模式切换
- **平时模式**：正常交通流量预测
- **维护模式**：模拟道路维护场景（流量放大1.3倍）

### API 接口

启动服务后访问 http://localhost:8000/docs 查看完整文档

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 服务状态检查 |
| GET | `/api/meta` | 获取元数据 |
| GET | `/api/history` | 获取历史数据 |
| GET | `/api/predict` | 获取预测数据 |
| GET | `/api/predict_maintenance` | 获取维护模式预测 |
| GET | `/api/road_network` | 获取路网数据 |

#### 请求示例

```javascript
// 获取预测数据
fetch('/api/predict?start_index=1000&duration_minutes=60')
  .then(res => res.json())
  .then(data => console.log(data));

// 获取路网数据
fetch('/api/road_network')
  .then(res => res.json())
  .then(data => console.log(data));
```

## 模型说明

### LSTM 模型

改进的 LSTM 时间序列预测模型，包含：
- 输入投影层（Linear + LayerNorm + GELU）
- 双向 LSTM 编码器
- 多头注意力机制
- 时间嵌入
- 输出投影层

```python
LSTMTimeSeriesModel(
    in_features=4,
    out_steps=48,
    hidden_size=128,
    num_layers=2,
    dropout=0.3,
    bidirectional=True
)
```

### STGCN 模型

时空图卷积网络，结合：
- 图卷积层（GraphConv）
- 时间卷积层（TemporalConv）
- 时空注意力机制（SpatioTemporalAttention）
- 残差连接

```python
STGCNModel(
    in_features=4,
    out_steps=48,
    num_nodes=7,
    num_blocks=2,
    t_kernel_size=3,
    num_filters=64,
    dropout=0.3
)
```

## 配置说明

主要配置位于 `src/config.py`：

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `SEQ_IN` | 输入历史步数 | 144 |
| `SEQ_OUT` | 预测步数 | 48 |
| `BATCH_SIZE` | 批次大小 | 16 |
| `LEARNING_RATE` | 学习率 | 0.001 |
| `EPOCHS` | 训练轮数 | 100 |

## 数据格式

### 交通数据 CSV

| 列名 | 类型 | 说明 |
|------|------|------|
| timestamp | datetime | 时间戳 |
| A_north_arrival | float | A路口北到达 |
| A_west_arrival | float | A路口西到达 |
| ... | ... | ... |

### 路网数据 TXT

每行一个坐标点：
```
[113.589972,24.684514]
[113.589886,24.684532]
...
```

## 开发指南

### 添加新模型

1. 在 `src/models/` 下创建新文件
2. 在 `src/models/__init__.py` 中导出
3. 更新 `src/config.py` 中的配置

### 运行测试

```bash
pytest tests/
```

## 许可证

MIT License

## 致谢

- [高德地图](https://lbs.amap.com/) - 地图服务
- [ECharts](https://echarts.apache.org/) - 数据可视化
- [PyTorch](https://pytorch.org/) - 深度学习框架
- [FastAPI](https://fastapi.tiangolo.com/) - Web 框架
