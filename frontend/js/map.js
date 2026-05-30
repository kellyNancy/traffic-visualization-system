let map;
let roadPolylines = {};
let roadSegments = {};
let mapInitialized = false;
let allCoordinates = [];

const SATURATION_THRESHOLD = 0.75;
const SUB_SEGMENTS_PER_ROAD = 8;

function getColorBySaturation(saturation) {
    if (saturation >= SATURATION_THRESHOLD) {
        return '#E53935';
    } else if (saturation >= SATURATION_THRESHOLD * 0.6) {
        return '#FF9800';
    } else {
        return '#43A047';
    }
}

function testColorChange() {
    console.log('测试整体渐变效果（所有道路）...');
    
    const roadNames = Object.keys(roadPolylines);
    const colorSequence = [
        { color: '#43A047', label: '畅通' },
        { color: '#8BC34A', label: '良好' },
        { color: '#CDDC39', label: '缓行' },
        { color: '#FFEB3B', label: '拥堵' },
        { color: '#FFC107', label: '严重' },
        { color: '#FF9800', label: '阻塞' },
        { color: '#FF5722', label: '接近' },
        { color: '#E53935', label: '外溢' }
    ];
    
    let allRoadSegments = [];
    
    if (window.gradientInterval) {
        clearInterval(window.gradientInterval);
    }
    
    roadNames.forEach(roadName => {
        if (roadPolylines[roadName]) {
            const segments = [];
            
            roadPolylines[roadName].forEach((polyline) => {
                const path = polyline.getPath();
                if (path && path.length >= 2) {
                    const subSegmentCount = SUB_SEGMENTS_PER_ROAD;
                    for (let i = 0; i < subSegmentCount; i++) {
                        const startPointIdx = Math.floor(i * (path.length - 1) / subSegmentCount);
                        const endPointIdx = Math.min(Math.floor((i + 1) * (path.length - 1) / subSegmentCount) + 1, path.length);
                        
                        const subPath = path.slice(startPointIdx, endPointIdx);
                        if (subPath.length >= 2) {
                            const subPolyline = new AMap.Polyline({
                                path: subPath,
                                strokeColor: '#43A047',
                                strokeWeight: 6,
                                strokeOpacity: 0.95
                            });
                            subPolyline.setMap(map);
                            segments.push(subPolyline);
                        }
                    }
                }
                polyline.hide();
            });
            
            allRoadSegments.push({ roadName: roadName, segments: segments });
        }
    });
    
    let currentStep = 0;
    
    window.gradientInterval = setInterval(() => {
        allRoadSegments.forEach((road) => {
            road.segments.forEach((segment, segIdx) => {
                const reverseIdx = SUB_SEGMENTS_PER_ROAD - 1 - segIdx;
                
                if (currentStep >= reverseIdx && currentStep < reverseIdx + colorSequence.length) {
                    const colorIdx = currentStep - reverseIdx;
                    segment.setOptions({ strokeColor: colorSequence[colorIdx].color });
                } else if (currentStep < reverseIdx) {
                    segment.setOptions({ strokeColor: '#43A047' });
                } else {
                    segment.setOptions({ strokeColor: colorSequence[colorSequence.length - 1].color });
                }
            });
        });
        
        if (currentStep < SUB_SEGMENTS_PER_ROAD) {
            updateStatusDisplay(`渐变: 远端→T字路口 (${currentStep + 1}/${SUB_SEGMENTS_PER_ROAD})`);
        } else {
            updateStatusDisplay('渐变完成');
        }
        
        currentStep++;
        
        if (currentStep >= SUB_SEGMENTS_PER_ROAD + colorSequence.length) {
            clearInterval(window.gradientInterval);
            allRoadSegments.forEach(road => {
                road.segments.forEach(segment => {
                    segment.setMap(null);
                });
            });
            roadNames.forEach(roadName => {
                if (roadPolylines[roadName]) {
                    roadPolylines[roadName].forEach(polyline => {
                        polyline.show();
                    });
                }
            });
            updateRoadColorsFromPrediction(window.currentPredictionData);
            updateStatusDisplay('渐变完成，已恢复正常');
        }
    }, 200);
}

function testWaveEffect() {
    console.log('测试道路波浪效果（单路）...');
    
    const roadNames = Object.keys(roadPolylines);
    const colorSequence = [
        { color: '#43A047', label: '畅通' },
        { color: '#8BC34A', label: '良好' },
        { color: '#CDDC39', label: '缓行' },
        { color: '#FFEB3B', label: '拥堵' },
        { color: '#FFC107', label: '严重' },
        { color: '#FF9800', label: '阻塞' },
        { color: '#FF5722', label: '接近' },
        { color: '#E53935', label: '外溢' }
    ];
    
    let roadSegments = [];
    let currentStep = 0;
    
    const selectedRoadName = roadNames[0];
    
    if (window.waveInterval) {
        clearInterval(window.waveInterval);
    }
    
    if (roadPolylines[selectedRoadName]) {
        const segments = [];
        
        roadPolylines[selectedRoadName].forEach((polyline) => {
            const path = polyline.getPath();
            if (path && path.length >= 2) {
                const subSegmentCount = SUB_SEGMENTS_PER_ROAD;
                for (let i = 0; i < subSegmentCount; i++) {
                    const startPointIdx = Math.floor(i * (path.length - 1) / subSegmentCount);
                    const endPointIdx = Math.min(Math.floor((i + 1) * (path.length - 1) / subSegmentCount) + 1, path.length);
                    
                    const subPath = path.slice(startPointIdx, endPointIdx);
                    if (subPath.length >= 2) {
                        const subPolyline = new AMap.Polyline({
                            path: subPath,
                            strokeColor: '#43A047',
                            strokeWeight: 6,
                            strokeOpacity: 0.95
                        });
                        subPolyline.setMap(map);
                        segments.push(subPolyline);
                    }
                }
            }
            polyline.hide();
        });
        
        roadSegments.push({ roadName: selectedRoadName, segments: segments });
    }
    
    roadNames.forEach(name => {
        if (name !== selectedRoadName && roadPolylines[name]) {
            roadPolylines[name].forEach(polyline => {
                polyline.show();
            });
        }
    });
    
    window.waveInterval = setInterval(() => {
        roadSegments.forEach((road) => {
            road.segments.forEach((segment, segIdx) => {
                const reverseIdx = SUB_SEGMENTS_PER_ROAD - 1 - segIdx;
                
                if (currentStep >= reverseIdx && currentStep < reverseIdx + colorSequence.length) {
                    const colorIdx = currentStep - reverseIdx;
                    segment.setOptions({ strokeColor: colorSequence[colorIdx].color });
                } else if (currentStep < reverseIdx) {
                    segment.setOptions({ strokeColor: '#43A047' });
                } else {
                    segment.setOptions({ strokeColor: colorSequence[colorSequence.length - 1].color });
                }
            });
        });
        
        if (currentStep < SUB_SEGMENTS_PER_ROAD) {
            updateStatusDisplay(`${selectedRoadName}: 波浪 远端→T字路口 (${currentStep + 1}/${SUB_SEGMENTS_PER_ROAD})`);
        } else {
            updateStatusDisplay(`${selectedRoadName}: 变色完成`);
        }
        
        currentStep++;
        
        if (currentStep >= SUB_SEGMENTS_PER_ROAD + colorSequence.length) {
            clearInterval(window.waveInterval);
            roadSegments.forEach(road => {
                road.segments.forEach(segment => {
                    segment.setMap(null);
                });
            });
            
            if (roadPolylines[selectedRoadName]) {
                roadPolylines[selectedRoadName].forEach(polyline => {
                    polyline.show();
                });
            }
            
            roadNames.forEach(name => {
                if (name !== selectedRoadName && roadPolylines[name]) {
                    roadPolylines[name].forEach(polyline => {
                        polyline.show();
                    });
                }
            });
            
            updateRoadColorsFromPrediction(window.currentPredictionData);
            updateStatusDisplay('道路波浪完成，已恢复正常');
        }
    }, 200);
}

function stopSegmentTest() {
    if (window.gradientInterval) clearInterval(window.gradientInterval);
    if (window.waveInterval) clearInterval(window.waveInterval);
    updateRoadColorsFromPrediction(window.currentPredictionData);
    updateStatusDisplay('已恢复正常');
}

function updateStatusDisplay(text) {
    const statusDiv = document.getElementById('roadStatus');
    if (statusDiv) {
        statusDiv.innerHTML = text;
    }
}

const NODE_TO_ROAD = {
    'A_N': '马坝大道北',
    'A_W': '韶州大道西',
    'A_E': '韶州大道东',
    'B_W': '韶州大道东',
    'B_S': '马坝大道南',
    'B_E': '马坝大道北',
    'B_N': '马坝大道南'
};

function initMap() {
    if (mapInitialized) {
        console.log('地图已经初始化');
        return;
    }

    if (!window.AMap) {
        console.error('高德地图SDK未加载');
        setTimeout(initMap, 100);
        return;
    }

    const container = document.getElementById('mapContainer');
    if (!container) {
        console.error('地图容器不存在');
        return;
    }

    try {
        map = new AMap.Map('mapContainer', {
            zoom: 14,
            center: [113.58, 24.69],
            viewMode: '2D',
            resizeEnable: true
        });

        roadPolylines = {};
        roadSegments = {};
        allCoordinates = [];

        loadAllRoadData();
        mapInitialized = true;
    } catch (error) {
        console.error('地图初始化失败:', error);
        container.innerHTML = '<div style="text-align: center; padding: 20px; color: #ff6b6b;">地图加载失败</div>';
    }
}

async function loadAllRoadData() {
    const roads = [
        { name: '韶州大道东', file: './GPSdata/Data/韶州大道 东.txt' },
        { name: '韶州大道西', file: './GPSdata/Data/韶州大道 西.txt' },
        { name: '马坝大道北', file: './GPSdata/Data/马坝大道 北.txt' },
        { name: '马坝大道南', file: './GPSdata/Data/马坝大道 南.txt' },
        { name: '道路1', file: './GPSdata/Data/1.txt' },
        { name: '道路2', file: './GPSdata/Data/2.txt' },
        { name: '立交出口1', file: './GPSdata/Data/立交出口1.txt' },
        { name: '立交出口2', file: './GPSdata/Data/立交出口2.txt' }
    ];

    try {
        console.log('开始加载道路数据...');
        const promises = roads.map(async (road) => {
            console.log('请求文件:', road.file);
            const response = await fetch(road.file);
            if (!response.ok) throw new Error(`加载${road.name}失败`);
            const data = await response.text();
            console.log('成功加载:', road.name, '数据长度:', data.length);
            return { name: road.name, data };
        });

        const results = await Promise.allSettled(promises);
        console.log('所有文件加载完成，开始解析...');

        results.forEach((result, index) => {
            if (result.status === 'fulfilled') {
                console.log('处理道路:', roads[index].name);
                try {
                    const coordinates = parseCoordinates(result.value.data);
                    console.log('解析坐标完成，点数:', coordinates.length);
                    const segments = divideIntoFourSegments(coordinates);
                    console.log('分段完成，段数:', segments.length);
                    roadSegments[result.value.name] = segments;

                    coordinates.forEach(coord => allCoordinates.push(coord));

                    segments.forEach((segment, segmentIndex) => {
                        drawRoadSegment(segment, result.value.name, segmentIndex);
                    });
                    console.log('绘制完成:', roads[index].name);
                } catch (e) {
                    console.error('处理道路出错:', roads[index].name, e);
                }
            } else {
                console.error('加载', roads[index].name, '失败:', result.reason);
            }
        });

        console.log('准备统计路段数...');
        console.log('roadPolylines:', roadPolylines);
        let totalSegments = 0;
        for (const road in roadPolylines) {
            console.log('道路:', road, '段数:', roadPolylines[road] ? roadPolylines[road].length : 'undefined');
            if (roadPolylines[road] && roadPolylines[road].length) {
                totalSegments += roadPolylines[road].length;
            }
        }
        console.log('所有道路数据加载完成，共', totalSegments, '个路段');
        adjustMapView();
    } catch (error) {
        console.error('数据加载失败:', error);
        console.error('Error stack:', error.stack);
    }
}

function parseCoordinates(text) {
    const lines = text.split('\n').filter(line => line.trim() !== '');
    const coordinates = [];

    lines.forEach(line => {
        try {
            let cleanLine = line.trim();
            let coord;

            cleanLine = cleanLine.replace(/^\d+[→:\s]+/, '');
            
            if (cleanLine.startsWith('[') && cleanLine.endsWith(']')) {
                coord = JSON.parse(cleanLine);
            } else {
                cleanLine = cleanLine.replace(/[\[\]]/g, '');
                const parts = cleanLine.split(',');
                if (parts.length === 2) {
                    coord = [parseFloat(parts[0].trim()), parseFloat(parts[1].trim())];
                }
            }

            if (coord && !isNaN(coord[0]) && !isNaN(coord[1]) && coord[0] > 0 && coord[1] > 0) {
                coordinates.push(coord);
            }
        } catch (e) {
        }
    });

    console.log('解析到', coordinates.length, '个坐标点');
    return coordinates;
}

function divideIntoFourSegments(coordinates) {
    console.log('开始分段，输入坐标数:', coordinates.length);
    if (coordinates.length < 2) {
        console.log('坐标点不足2个');
        return [];
    }

    if (coordinates.length < 4) {
        console.log('坐标点少于4个，整条路作为一段');
        return [coordinates];
    }

    const segmentSize = coordinates.length / 4;
    console.log('每段约', segmentSize, '个点');
    const segments = [];

    for (let i = 0; i < 4; i++) {
        const startIdx = Math.floor(i * segmentSize);
        const endIdx = i === 3 ? coordinates.length : Math.floor((i + 1) * segmentSize);
        
        let actualEndIdx = Math.min(Math.max(endIdx, startIdx + 2), coordinates.length);
        
        if (endIdx >= coordinates.length) {
            actualEndIdx = coordinates.length;
        }
        
        const segment = coordinates.slice(startIdx, actualEndIdx);
        
        if (i > 0 && segments.length > 0 && segments[i-1].length > 0) {
            const prevLastPoint = segments[i-1][segments[i-1].length - 1];
            if (segment.length > 0 && 
                (segment[0][0] !== prevLastPoint[0] || segment[0][1] !== prevLastPoint[1])) {
                segment.unshift([...prevLastPoint]);
            }
        }
        
        console.log('段', i, ': 从', startIdx, '到', actualEndIdx, '-', segment.length, '个点');
        if (segment.length > 1) {
            segments.push(segment);
        }
    }

    console.log('分段完成，共', segments.length, '个路段');
    return segments;
}

function drawRoadSegment(segment, roadName, segmentIndex) {
    const polyline = new AMap.Polyline({
        path: segment,
        strokeColor: '#00FF00',
        strokeWeight: 6,
        strokeOpacity: 0.8
    });

    polyline._roadName = roadName;
    polyline._segmentIndex = segmentIndex;
    polyline._segmentId = `${roadName}_seg${segmentIndex}`;

    polyline.setMap(map);

    if (!roadPolylines[roadName]) {
        roadPolylines[roadName] = [];
    }
    roadPolylines[roadName].push(polyline);

    console.log('绘制路段:', roadName, '- 段', segmentIndex, '点数:', segment.length);
}

function updateRoadColorsByCongestion(congestionData) {
    console.log('更新道路颜色:', congestionData);

    roadPolylines.forEach(polyline => {
        const roadName = polyline._roadName;
        const segIndex = polyline._segmentIndex;

        let congestionLevel = 0;

        for (const [node, road] of Object.entries(NODE_TO_ROAD)) {
            if (road === roadName && congestionData && congestionData.nodes && congestionData.nodes[node]) {
                const levels = congestionData.nodes[node].congestion_levels;
                if (levels && levels.length > 0) {
                    const level = Number(levels[0]) || 0;
                    if (level > congestionLevel) {
                        congestionLevel = level;
                    }
                }
            }
        }

        let color = '#43A047';
        if (congestionLevel >= 1) {
            color = '#E53935';
        }

        polyline.setOptions({ strokeColor: color });
    });
}

function updateRoadColorsFromPrediction(predictionData) {
    console.log('根据预测数据更新颜色:', predictionData);

    if (!predictionData || !predictionData.nodes) return;

    const roadSaturation = {};

    for (const roadName in roadPolylines) {
        roadSaturation[roadName] = 0;
    }

    for (const [node, road] of Object.entries(NODE_TO_ROAD)) {
        if (predictionData.nodes[node]) {
            const nodeData = predictionData.nodes[node];

            if (nodeData.congestion_levels && nodeData.congestion_levels.length > 0) {
                const level = Number(nodeData.congestion_levels[0]) || 0;
                let saturation = 0;
                if (level === 2) saturation = 1.0;
                else if (level === 1) saturation = 0.6;
                else saturation = 0.2;

                if (roadSaturation[road] !== undefined && saturation > roadSaturation[road]) {
                    roadSaturation[road] = saturation;
                }
            }
        }
    }

    console.log('道路饱和度:', roadSaturation);

    for (const [roadName, saturation] of Object.entries(roadSaturation)) {
        const color = getColorBySaturation(saturation);

        if (roadPolylines[roadName]) {
            roadPolylines[roadName].forEach(polyline => {
                polyline.setOptions({ strokeColor: color });
            });
        }
    }
}

function highlightSelectedRoad(roadName) {
    if (roadName === 'all') {
        updateRoadColorsFromPrediction(window.currentPredictionData);
        return;
    }

    for (const [name, polylines] of Object.entries(roadPolylines)) {
        polylines.forEach(polyline => {
            const isSelected = name === roadName;
            polyline.setOptions({
                strokeWeight: isSelected ? 8 : 6,
                strokeColor: isSelected ? '#FF0000' : '#00FF00',
                zIndex: isSelected ? 100 : 10
            });
        });
    }
}

const ROAD_MAPPING = {
    'A_N': '马坝大道北',
    'A_S': '马坝大道南',
    'A_W': '韶州大道西',
    'A_E': '韶州大道东',
    'B_N': '韶州大道东',
    'B_S': '韶州大道西',
    'B_W': '马坝大道北',
    'B_E': '马坝大道南'
};

function centerOnSelectedRoad() {
    const intersection = document.getElementById('intersectionSelect')?.value;
    const direction = document.getElementById('directionSelect')?.value;
    
    if (!intersection || !direction) {
        console.warn('未选择交叉口或方向');
        return;
    }
    
    const roadKey = intersection + '_' + direction;
    const roadName = ROAD_MAPPING[roadKey];
    
    if (!roadName) {
        console.warn('未找到对应的道路:', roadKey);
        return;
    }
    
    console.log('定位到道路:', roadName);
    
    const polylines = roadPolylines[roadName];
    if (!polylines || polylines.length === 0) {
        console.warn('道路没有线段数据:', roadName);
        return;
    }
    
    highlightSelectedRoad(roadName);
    updateSingleRoadWave(roadName);
    map.setFitView(polylines, [80, 80, 80, 80], true);
}

function updateSingleRoadWave(roadName) {
    if (window.gradientInterval) {
        clearInterval(window.gradientInterval);
    }
    
    const colorSequence = [
        { color: '#43A047', label: '畅通' },
        { color: '#8BC34A', label: '良好' },
        { color: '#CDDC39', label: '缓行' },
        { color: '#FFEB3B', label: '拥堵' },
        { color: '#FFC107', label: '严重' },
        { color: '#FF9800', label: '阻塞' },
        { color: '#FF5722', label: '接近' },
        { color: '#E53935', label: '外溢' }
    ];
    
    const SUB_SEGMENTS_PER_ROAD = 8;
    let currentStep = 0;
    const totalSteps = colorSequence.length + SUB_SEGMENTS_PER_ROAD;
    
    window.gradientInterval = setInterval(() => {
        const segments = roadSegments[roadName];
        if (!segments || segments.length === 0) {
            clearInterval(window.gradientInterval);
            return;
        }
        
        segments.forEach((segment, segIdx) => {
            const reverseIdx = SUB_SEGMENTS_PER_ROAD - 1 - segIdx;
            if (segment && segment.map) {
                if (currentStep >= reverseIdx && currentStep < reverseIdx + colorSequence.length) {
                    const colorIdx = currentStep - reverseIdx;
                    segment.map(polyline => {
                        if (polyline && polyline.setOptions) {
                            polyline.setOptions({ strokeColor: colorSequence[colorIdx].color });
                        }
                    });
                } else if (currentStep < reverseIdx) {
                    segment.map(polyline => {
                        if (polyline && polyline.setOptions) {
                            polyline.setOptions({ strokeColor: '#43A047' });
                        }
                    });
                } else {
                    segment.map(polyline => {
                        if (polyline && polyline.setOptions) {
                            polyline.setOptions({ strokeColor: colorSequence[colorSequence.length - 1].color });
                        }
                    });
                }
            }
        });
        
        currentStep++;
        if (currentStep >= totalSteps) {
            currentStep = 0;
        }
    }, 300);
}

function adjustMapView() {
    if (!map) {
        console.warn('地图对象未初始化');
        return;
    }
    
    const allPolylines = [];
    for (const road in roadPolylines) {
        if (roadPolylines[road]) {
            allPolylines.push(...roadPolylines[road]);
        }
    }

    if (allPolylines.length === 0) {
        console.warn('没有可显示的道路');
        return;
    }
    map.setFitView(allPolylines);
}

window.getMap = () => map;
window.highlightSelectedRoad = highlightSelectedRoad;
window.updateRoadColorsByCongestion = updateRoadColorsByCongestion;
window.updateRoadColorsFromPrediction = updateRoadColorsFromPrediction;
window.initMap = initMap;
window.centerOnSelectedRoad = centerOnSelectedRoad;
window.updateSingleRoadWave = updateSingleRoadWave;

window.onload = function() {
    setTimeout(initMap, 300);
};
