// 图表实例
let charts = {};

// 初始化所有图表
function initAllCharts() {
    initQueueLengthChart();
    initTrafficVolumeChart();
    initPredictedQueueLengthChart();
    initCongestionLevelChart();
    initDissipationTimeChart();
}

// 排队长度时变曲线
function initQueueLengthChart() {
    const chart = echarts.init(document.getElementById('queueLengthChart'));
    const option = {
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'cross',
                label: {
                    backgroundColor: '#6a7985'
                }
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: [
            {
                type: 'category',
                boundaryGap: false,
                data: [],
                axisLine: {
                    lineStyle: {
                        color: '#64ffda'
                    }
                },
                axisLabel: {
                    color: '#e6f1ff'
                }
            }
        ],
        yAxis: [
            {
                type: 'value',
                name: '排队长度(m)',
                nameTextStyle: {
                    color: '#64ffda'
                },
                axisLine: {
                    lineStyle: {
                        color: '#64ffda'
                    }
                },
                axisLabel: {
                    color: '#e6f1ff'
                },
                splitLine: {
                    lineStyle: {
                        color: 'rgba(58, 132, 255, 0.1)'
                    }
                }
            }
        ],
        series: [
            {
                name: '排队长度',
                type: 'line',
                stack: 'Total',
                areaStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: 'rgba(58, 132, 255, 0.5)' },
                        { offset: 1, color: 'rgba(58, 132, 255, 0.1)' }
                    ])
                },
                emphasis: {
                    focus: 'series'
                },
                lineStyle: {
                    color: '#3a84ff',
                    width: 3
                },
                symbol: 'circle',
                symbolSize: 8,
                itemStyle: {
                    color: '#64ffda'
                },
                data: []
            }
        ]
    };
    chart.setOption(option);
    charts.queueLengthChart = chart;
}

// 车流量统计
function initTrafficVolumeChart() {
    const chart = echarts.init(document.getElementById('trafficVolumeChart'));
    const option = {
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'shadow'
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: [],
            axisLine: {
                lineStyle: {
                    color: '#64ffda'
                }
            },
            axisLabel: {
                color: '#e6f1ff',
                rotate: 45
            }
        },
        yAxis: {
            type: 'value',
            name: '车流量(辆/h)',
            nameTextStyle: {
                color: '#64ffda'
            },
            axisLine: {
                lineStyle: {
                    color: '#64ffda'
                }
            },
            axisLabel: {
                color: '#e6f1ff'
            },
            splitLine: {
                lineStyle: {
                    color: 'rgba(58, 132, 255, 0.1)'
                }
            }
        },
        series: [
            {
                name: '车流量',
                type: 'bar',
                data: [],
                itemStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: '#3a84ff' },
                        { offset: 1, color: '#64ffda' }
                    ])
                },
                emphasis: {
                    itemStyle: {
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            { offset: 0, color: '#64ffda' },
                            { offset: 1, color: '#3a84ff' }
                        ])
                    }
                }
            }
        ]
    };
    chart.setOption(option);
    charts.trafficVolumeChart = chart;
}

// 获取以当前时间点为中心的预测数据
function getCenteredPredictionData(predSeries, timeLabels, centerIndex = null) {
    const halfWindow = 5;
    const fullDataLen = predSeries.length;
    const centerIdx = centerIndex !== null ? centerIndex : Math.floor(fullDataLen / 2);
    
    let leftStart = centerIdx - halfWindow;
    let rightEnd = centerIdx + halfWindow + 3;
    
    if (leftStart < 0) {
        rightEnd += Math.abs(leftStart);
        leftStart = 0;
    }
    if (rightEnd >= fullDataLen) {
        rightEnd = fullDataLen - 1;
        leftStart = Math.max(0, rightEnd - halfWindow * 2 - 3);
    }
    
    const labels = timeLabels.slice(leftStart, rightEnd + 1);
    const len = labels.length;
    
    const historyReal = new Array(len).fill(null);
    const futurePred = new Array(len).fill(null);
    
    for (let i = 0; i < len; i++) {
        const globalIdx = leftStart + i;
        if (globalIdx >= 0 && globalIdx < predSeries.length) {
            if (globalIdx <= centerIdx) {
                historyReal[i] = predSeries[globalIdx];
            }
            if (globalIdx >= centerIdx) {
                futurePred[i] = predSeries[globalIdx];
            }
        }
    }
    
    return {
        labels,
        historyReal,
        futurePred,
        centerIdx: centerIdx - leftStart,
        globalCenterIdx: centerIdx
    };
}

// 全局变量存储当前时间索引
let currentTimeIndex = null;
let realtimeInterval = null;

// 根据当前系统时间计算对应的索引
function getCurrentTimeIndex() {
    const now = new Date();
    const currentMinutes = now.getHours() * 60 + now.getMinutes();
    const step = 5;
    return Math.floor(currentMinutes / step);
}

// 启动实时更新
function startRealtimeUpdate() {
    if (realtimeInterval) {
        clearInterval(realtimeInterval);
    }
    
    function updateRealtime() {
        const idx = getCurrentTimeIndex();
        currentTimeIndex = idx;
        
        const inter = document.getElementById('intersectionSelect');
        const dir = document.getElementById('directionSelect');
        const node = inter.value + '_' + dir.value;
        
        window.updateChartsForNode(node, idx);
        
        updateSliderToCurrentTime();
    }
    
    updateRealtime();
    realtimeInterval = setInterval(updateRealtime, 30000);
}

// 更新滑块到当前时间
function updateSliderToCurrentTime() {
    const slider = document.getElementById('startSlider');
    const label = document.getElementById('startLabel');
    if (!slider || !label) return;
    
    const idx = getCurrentTimeIndex();
    slider.value = idx;
    
    const minutes = idx * 5;
    const hh = Math.floor(minutes / 60);
    const mm = minutes % 60;
    const timeStr = String(hh).padStart(2, '0') + ':' + String(mm).padStart(2, '0');
    const dateStr = new Date().toISOString().slice(0, 10);
    label.textContent = dateStr + ' ' + timeStr;
}

// 预测排队长度 - 以当前时间点为中心的对比图
function initPredictedQueueLengthChart() {
    const chart = echarts.init(document.getElementById('predictedQueueLengthChart'));
    const option = {
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'cross',
                label: {
                    backgroundColor: '#6a7985'
                }
            }
        },
        legend: {
            data: ['历史真实值', '未来预测值'],
            textStyle: {
                color: '#e6f1ff'
            },
            top: 30
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            boundaryGap: false,
            data: [],
            axisLine: {
                lineStyle: {
                    color: '#64ffda'
                }
            },
            axisLabel: {
                color: '#e6f1ff',
                interval: 0,
                rotate: 45
            }
        },
        yAxis: {
            type: 'value',
            name: '排队长度(m)',
            nameTextStyle: {
                color: '#64ffda'
            },
            axisLine: {
                lineStyle: {
                    color: '#64ffda'
                }
            },
            axisLabel: {
                color: '#e6f1ff'
            },
            splitLine: {
                lineStyle: {
                    color: 'rgba(58, 132, 255, 0.1)'
                }
            }
        },
        series: [
            {
                name: '历史真实值',
                type: 'line',
                data: [],
                lineStyle: {
                    color: '#3a84ff',
                    width: 3
                },
                symbol: 'circle',
                symbolSize: 6,
                connectNulls: false
            },
            {
                name: '未来预测值',
                type: 'line',
                data: [],
                lineStyle: {
                    color: '#ff6b6b',
                    width: 3,
                    type: 'dashed'
                },
                symbol: 'triangle',
                symbolSize: 6,
                connectNulls: false
            }
        ]
    };
    chart.setOption(option);
    charts.predictedQueueLengthChart = chart;
}

// 暴露函数
window.updatePredictedQueueLengthChart = function(data, centerIndex) {};

// 拥堵等级分布
function initCongestionLevelChart() {
    const chart = echarts.init(document.getElementById('congestionLevelChart'));
    const option = {
        tooltip: {
            trigger: 'item'
        },
        legend: {
            orient: 'vertical',
            left: 'left',
            textStyle: {
                color: '#e6f1ff'
            }
        },
        series: [
            {
                name: '拥堵等级',
                type: 'pie',
                radius: '60%',
                center: ['50%', '60%'],
                data: [
                    { value: 0, name: '轻度拥堵', itemStyle: { color: '#4caf50' } },
                    { value: 0, name: '中度拥堵', itemStyle: { color: '#ff9800' } },
                    { value: 0, name: '重度拥堵', itemStyle: { color: '#f44336' } }
                ],
                emphasis: {
                    itemStyle: {
                        shadowBlur: 10,
                        shadowOffsetX: 0,
                        shadowColor: 'rgba(0, 0, 0, 0.5)'
                    }
                },
                label: {
                    color: '#e6f1ff'
                },
                labelLine: {
                    lineStyle: {
                        color: '#64ffda'
                    }
                }
            }
        ]
    };
    chart.setOption(option);
    charts.congestionLevelChart = chart;
}

// 消散时间预测
function initDissipationTimeChart() {
    const chart = echarts.init(document.getElementById('dissipationTimeChart'));
    const option = {
        tooltip: {
            trigger: 'axis',
            axisPointer: {
                type: 'cross',
                label: {
                    backgroundColor: '#6a7985'
                }
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            containLabel: true
        },
        xAxis: [
            {
                type: 'category',
                boundaryGap: false,
                data: [],
                axisLine: {
                    lineStyle: {
                        color: '#64ffda'
                    }
                },
                axisLabel: {
                    color: '#e6f1ff'
                }
            }
        ],
        yAxis: [
            {
                type: 'value',
                name: '消散时间(min)',
                nameTextStyle: {
                    color: '#64ffda'
                },
                axisLine: {
                    lineStyle: {
                        color: '#64ffda'
                    }
                },
                axisLabel: {
                    color: '#e6f1ff'
                },
                splitLine: {
                    lineStyle: {
                        color: 'rgba(58, 132, 255, 0.1)'
                    }
                }
            }
        ],
        series: [
            {
                name: '消散时间',
                type: 'line',
                stack: 'Total',
                smooth: true,
                lineStyle: {
                    color: '#64ffda',
                    width: 3
                },
                areaStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: 'rgba(100, 255, 218, 0.5)' },
                        { offset: 1, color: 'rgba(100, 255, 218, 0.1)' }
                    ])
                },
                emphasis: {
                    focus: 'series'
                },
                symbol: 'circle',
                symbolSize: 8,
                itemStyle: {
                    color: '#3a84ff'
                },
                data: []
            }
        ]
    };
    chart.setOption(option);
    charts.dissipationTimeChart = chart;
}

// 更新所有图表数据（移除对 mockData 的依赖）
function updateAllCharts() {
    // 图表会通过 updateChartsForNode 进行更新
}

window.updateAllCharts = updateAllCharts;

// 交叉口和进口道选择
const INTERSECTIONS = { 'A': '韶赣高速曲江出口 - 韶州大道', 'B': '韶州大道 - 马坝大道' };
const DIRECTIONS = ['N','S','W','E'];

function formatTimeLabel(iso) {
    try {
        const d = new Date(iso);
        return d.getHours() + ':' + String(d.getMinutes()).padStart(2,'0');
    } catch(e) { return iso; }
}

// 从后端按节点获取并更新图表
window.updateChartsForNode = async function(nodeKey, start_index=0, duration_minutes=120) {
    try {
        const res = await fetch(`${API_BASE}/api/predict?start_index=${start_index}&duration_minutes=${duration_minutes}`);
        if(!res.ok) { console.warn('预测接口错误', res.status); return; }
        const j = await res.json();
        if(j.code !== 0 || !j.data || !j.data.nodes) { console.warn('预测返回结构异常'); return; }
        const node = j.data.nodes[nodeKey];
        if(!node) { console.warn('指定节点无数据', nodeKey); return; }

        const timestamps = node.timestamps || [];
        const T = timestamps.length || 0;
        const timeLabelsNew = timestamps.map(formatTimeLabel);

        // predicted and observed series
        const predSeries = (node.predicted_queue_lengths_m || node.queue_lengths_m || []).map(v=>Number(v));
        const histSeries = (node.observed_queue_lengths_m || []).map(v=>Number(v));

        // ensure arrays length T
        while(histSeries.length < T) histSeries.push(null);
        while(predSeries.length < T) predSeries.push(null);

        // congestion levels mapping
        const cong = (node.congestion_levels || []).map(c => {
            if (typeof c === 'number' || /^[0-2]$/.test(String(c))) {
                return {0:'轻度拥堵',1:'中度拥堵',2:'重度拥堵'}[Number(c)] || '轻度拥堵';
            }
            return String(c);
        });

        // dissipate time series
        const dissArray = (node.dissipate_time_series_min && node.dissipate_time_series_min.length>=T) ? 
            node.dissipate_time_series_min.slice(0,T) : Array(T).fill(Number(node.dissipate_time_min) || 0);

        // trafficVolume: estimate from arrivals or predictions
        const trafficSource = node.observed_arrivals_per_hour || 
            (node.observed_arrivals_per_5min && node.observed_arrivals_per_5min.map(v => v ? v * 12 : null));
        const trafficEst = trafficSource || [];

        // apply to charts
        if (charts.queueLengthChart) {
            charts.queueLengthChart.setOption({
                xAxis: { data: timeLabelsNew },
                series: [{ data: histSeries.filter(v => v !== null) }]
            });
        }
        if (charts.trafficVolumeChart) {
            charts.trafficVolumeChart.setOption({
                xAxis: { data: timeLabelsNew },
                series: [{ data: trafficEst }]
            });
        }
        if (charts.predictedQueueLengthChart) {
            const centerIdx = Math.floor(T / 2);
            const predData = getCenteredPredictionData(predSeries, timeLabelsNew, centerIdx);
            
            charts.predictedQueueLengthChart.setOption({
                xAxis: { data: predData.labels },
                series: [
                    { name: '历史真实值', data: predData.historyReal },
                    { name: '未来预测值', data: predData.futurePred }
                ]
            });
        }
        if (charts.congestionLevelChart) {
            // count labels
            const counts = { '轻度拥堵':0, '中度拥堵':0, '重度拥堵':0 };
            cong.forEach(l => { 
                if(counts[l] !== undefined) counts[l] += 1; 
            });
            
            charts.congestionLevelChart.setOption({
                series: [{ 
                    data: [
                        { value: counts['轻度拥堵'], name: '轻度拥堵', itemStyle: { color: '#4caf50' } },
                        { value: counts['中度拥堵'], name: '中度拥堵', itemStyle: { color: '#ff9800' } },
                        { value: counts['重度拥堵'], name: '重度拥堵', itemStyle: { color: '#f44336' } }
                    ] 
                }]
            });
        }
        if (charts.dissipationTimeChart) {
            charts.dissipationTimeChart.setOption({
                xAxis: { data: timeLabelsNew },
                series: [{ data: dissArray }]
            });
        }

        console.log('Charts updated for node', nodeKey);
    } catch(err) { 
        console.error('更新节点图表失败', err); 
    }
};

// 页面加载完成后初始化图表
document.addEventListener('DOMContentLoaded', function() {
    setTimeout(initAllCharts, 500);
    
    setTimeout(() => {
        startRealtimeUpdate();
    }, 1500);

    // fetch meta for latest day base
    let LATEST_DAY_BASE = 0;
    let LATEST_DAY_DATE = null; // ISO date
    async function loadMetaAndInit() {
        try {
            const r = await fetch(`${API_BASE}/api/meta`);
            if(r.ok) { 
                const j = await r.json(); 
                if(j.code===0 && j.data) { 
                    LATEST_DAY_BASE = Number(j.data.latest_day_start_idx || 0); 
                    LATEST_DAY_DATE = j.data.latest_day_date; 
                } 
            }
        } catch(e) { console.warn('获取 meta 失败', e); }
        // update slider label immediately
        updateSliderLabel();
        // initial charts load
        bindSelectorsAndSlider();
    }

    // bind selectors and slider behavior
    function bindSelectorsAndSlider() {
        const inter = document.getElementById('intersectionSelect');
        const dir = document.getElementById('directionSelect');
        const slider = document.getElementById('startSlider');
        const label = document.getElementById('startLabel');
        if(!inter || !dir || !slider || !label) return;

        function setDirectionOptionsForIntersection() {
            const val = inter.value;
            // If intersection A, remove 南 (S)
            const hasS = Array.from(dir.options).some(o=>o.value==='S');
            if(val === 'A' && hasS) {
                for(let i=0;i<dir.options.length;i++) { 
                    if(dir.options[i].value==='S') { 
                        dir.remove(i); 
                        break; 
                    } 
                }
                if(!Array.from(dir.options).some(o=>o.value===dir.value)) dir.value = dir.options[0] ? dir.options[0].value : 'N';
            } else if(val !== 'A' && !hasS) {
                const opt = document.createElement('option'); 
                opt.value='S'; 
                opt.text='南';
                if(dir.options.length>=1) dir.add(opt, dir.options[1]); 
                else dir.add(opt);
            }
        }

        function getCurrentStartIndex() { 
            return LATEST_DAY_BASE + Number(slider.value); 
        }

        function updateSliderLabel() {
            const step = Number(document.getElementById('startSlider').value || 0);
            const minutes = step * 5; 
            const hh = Math.floor(minutes/60); 
            const mm = minutes%60;
            const timeStr = String(hh).padStart(2,'0') + ':' + String(mm).padStart(2,'0');
            const dateStr = LATEST_DAY_DATE ? (new Date(LATEST_DAY_DATE)).toISOString().slice(0,10) : '最新可用日';
            label.textContent = dateStr + ' ' + timeStr;
        }

        // initial direction options
        setDirectionOptionsForIntersection();

        inter.addEventListener('change', () => {
            setDirectionOptionsForIntersection();
            const node = inter.value + '_' + dir.value; 
            window.updateChartsForNode(node, getCurrentStartIndex()); 
        });
        dir.addEventListener('change', () => { 
            const node = inter.value + '_' + dir.value; 
            window.updateChartsForNode(node, getCurrentStartIndex()); 
        });

        slider.addEventListener('input', () => { updateSliderLabel(); });
        slider.addEventListener('change', () => { 
            const node = inter.value + '_' + dir.value; 
            window.updateChartsForNode(node, getCurrentStartIndex()); 
        });

        const defaultNode = inter.value + '_' + dir.value;
        window.updateChartsForNode(defaultNode, getCurrentStartIndex());
    }

    function updateSliderLabel() {
        const lbl = document.getElementById('startLabel'); 
        if(!lbl) return;
        const step = Number(document.getElementById('startSlider').value || 0);
        const minutes = step * 5; 
        const hh = Math.floor(minutes/60); 
        const mm = minutes%60;
        const timeStr = String(hh).padStart(2,'0') + ':' + String(mm).padStart(2,'0');
        const dateStr = LATEST_DAY_DATE ? (new Date(LATEST_DAY_DATE)).toISOString().slice(0,10) : '最新可用日';
        lbl.textContent = dateStr + ' ' + timeStr;
    }

    loadMetaAndInit();
});

// 窗口大小改变时调整图表大小
window.addEventListener('resize', function() {
    Object.values(charts).forEach(chart => {
        if (chart) {
            chart.resize();
        }
    });
});
