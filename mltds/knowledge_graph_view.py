import json
import os
from django.http import JsonResponse
from django.conf import settings

# 简单的名称映射，用于将英文代号映射到中文名称以匹配图谱节点
NAME_MAPPING = {
    "HF_2E": "雄风-2E",
    "Harpoon": "鱼叉",
    "HIMARS": "海马斯",
    "MIM_104": "爱国者",
    "Thunderbolt_2000": "雷霆-2000"
}

def generate_knowledge_graph(request):
    target_name = request.GET.get('target_name')
    event_id = request.GET.get('event_id')

    if not target_name:
        return JsonResponse({'error': 'Missing target_name parameter'}, status=400)

    # 基础路径: backend/mltds/static/mltds
    # 假设 settings.BASE_DIR 指向 backend 目录
    # 如果 settings.BASE_DIR 是 /home/sdc/yangziyan/mars3d-backend/backend
    base_path = os.path.join(settings.BASE_DIR, 'mltds', 'static', 'mltds')
    
    # 1. 读取武器图谱
    weapon_file_path = os.path.join(base_path, 'knowledge_graph', target_name, f'{target_name}.json')
    
    nodes = {} # id -> node
    links = []
    
    # 尝试读取武器数据
    if os.path.exists(weapon_file_path):
        try:
            with open(weapon_file_path, 'r', encoding='utf-8') as f:
                weapon_data = json.load(f)
                
            for path in weapon_data:
                p = path.get('p', {})
                segments = p.get('segments', [])
                
                # 处理单个节点的情况 (如果没有 segments)
                start_node = p.get('start')
                if start_node:
                    nid = str(start_node['identity'])
                    if nid not in nodes:
                        nodes[nid] = {
                            'id': nid,
                            'name': start_node['properties'].get('name', 'Unknown'),
                            'label': start_node['labels'][0] if start_node['labels'] else 'Unknown',
                            'properties': start_node['properties'],
                            'category': 0
                        }

                end_node = p.get('end')
                if end_node:
                    nid = str(end_node['identity'])
                    if nid not in nodes:
                        nodes[nid] = {
                            'id': nid,
                            'name': end_node['properties'].get('name', 'Unknown'),
                            'label': end_node['labels'][0] if end_node['labels'] else 'Unknown',
                            'properties': end_node['properties'],
                            'category': 1
                        }

                for segment in segments:
                    start = segment['start']
                    end = segment['end']
                    rel = segment['relationship']
                    
                    # 确保节点存在
                    s_id = str(start['identity'])
                    e_id = str(end['identity'])
                    
                    if s_id not in nodes:
                        nodes[s_id] = {
                            'id': s_id,
                            'name': start['properties'].get('name', 'Unknown'),
                            'label': start['labels'][0] if start['labels'] else 'Unknown',
                            'properties': start['properties'],
                            'category': 0
                        }
                    if e_id not in nodes:
                        nodes[e_id] = {
                            'id': e_id,
                            'name': end['properties'].get('name', 'Unknown'),
                            'label': end['labels'][0] if end['labels'] else 'Unknown',
                            'properties': end['properties'],
                            'category': 1
                        }
                    
                    # 添加边
                    links.append({
                        'source': s_id,
                        'target': e_id,
                        'name': rel['type']
                    })
        except Exception as e:
            print(f"Error reading weapon file: {e}")
            return JsonResponse({'error': f'Error reading weapon data: {str(e)}'}, status=500)
    else:
        # 如果找不到文件，返回空或者错误
        # 为了演示，我们可以返回一个空的结构，或者报错
        return JsonResponse({'error': f'Weapon data not found for {target_name}'}, status=404)

    # 2. 读取并合并事件数据
    if event_id:
        # 处理 event_id 格式，例如 "event_1" -> "event1.json"
        # 假设 event_id 传递的是 "event_1"
        # 文件夹名: event_1, 文件名: event1.json
        folder_name = event_id
        file_name = event_id.replace('_', '') + '.json'
        event_file_path = os.path.join(base_path, 'RZtest', folder_name, file_name)
        
        if os.path.exists(event_file_path):
            try:
                with open(event_file_path, 'r', encoding='utf-8') as f:
                    event_data_list = json.load(f)
                
                if event_data_list:
                    event_info = event_data_list[0]
                    
                    # 创建事件节点
                    # 使用一个特殊的 ID 避免冲突
                    event_node_id = f"event_{event_id}"
                    
                    # 格式化时间
                    timestamp = event_info.get('timestamp', '')
                    
                    nodes[event_node_id] = {
                        'id': event_node_id,
                        'name': f"检测事件: {event_id}",
                        'label': 'Event',
                        'properties': {
                            '时间': timestamp,
                            '坐标': str(event_info.get('coordinates', {}))
                        },
                        'category': 2, # 红色或其他颜色
                        'symbolSize': 40
                    }
                    
                    # 寻找连接点
                    # 目标中文名
                    target_cn_name = NAME_MAPPING.get(target_name, target_name)
                    
                    matched_node_id = None
                    
                    # 策略1: 寻找名字完全匹配的节点
                    for nid, node in nodes.items():
                        if node['name'] == target_cn_name:
                            matched_node_id = nid
                            break
                    
                    # 策略2: 寻找名字包含的节点
                    if not matched_node_id:
                        for nid, node in nodes.items():
                            if target_cn_name in node['name']:
                                matched_node_id = nid
                                break
                                
                    # 策略3: 连接到任意一个 Label 为 "导弹" 或 "Weapon" 的节点
                    if not matched_node_id:
                        for nid, node in nodes.items():
                            if '导弹' in node['label'] or 'Weapon' in node['label']:
                                matched_node_id = nid
                                break
                    
                    # 策略4: 连接到第一个节点 (兜底)
                    if not matched_node_id and nodes:
                        matched_node_id = list(nodes.keys())[0]
                        
                    if matched_node_id:
                        # 遍历所有事件条目
                        for idx, event_item in enumerate(event_data_list):
                            event_type = event_item.get('type')
                            base_node_id = f"event_{event_id}_{idx}"
                            
                            if event_type == 'Detection':
                                # 创建检测节点
                                timestamp = event_item.get('timestamp', '')
                                coords = event_item.get('coordinates', {})
                                coord_str = f"({coords.get('longitude')}, {coords.get('latitude')})"
                                
                                nodes[base_node_id] = {
                                    'id': base_node_id,
                                    'name': '检测发现',
                                    'label': 'Event',
                                    'properties': {
                                        '时间': timestamp,
                                        '坐标': coord_str,
                                        '置信度': str(event_item.get('detections', [{}])[0].get('confidence', 'N/A'))
                                    },
                                    'category': 2
                                }
                                links.append({
                                    'source': base_node_id,
                                    'target': matched_node_id,
                                    'name': '检测目标'
                                })
                                
                            elif event_type == 'Intelligence':
                                # 创建情报节点
                                nodes[base_node_id] = {
                                    'id': base_node_id,
                                    'name': '情报分析',
                                    'label': 'Intelligence',
                                    'properties': {
                                        '来源': event_item.get('source', '未知'),
                                        '时间': event_item.get('timestamp', '')
                                    },
                                    'category': 3
                                }
                                links.append({
                                    'source': base_node_id,
                                    'target': matched_node_id,
                                    'name': '关联情报'
                                })
                                
                                # 提取实体
                                entities = event_item.get('entities_extracted', {})
                                for key, value in entities.items():
                                    sub_node_id = f"{base_node_id}_{key}"
                                    nodes[sub_node_id] = {
                                        'id': sub_node_id,
                                        'name': str(value),
                                        'label': 'Info',
                                        'properties': {'类型': key},
                                        'category': 4
                                    }
                                    links.append({
                                        'source': sub_node_id,
                                        'target': base_node_id,
                                        'name': key
                                    })

                            elif event_type == 'Decision from LLM':
                                # 创建决策节点
                                nodes[base_node_id] = {
                                    'id': base_node_id,
                                    'name': '决策建议',
                                    'label': 'Decision',
                                    'properties': {
                                        '决策': event_item.get('decision', ''),
                                        '置信度': str(event_item.get('confidence_score', ''))
                                    },
                                    'category': 5
                                }
                                links.append({
                                    'source': base_node_id,
                                    'target': matched_node_id,
                                    'name': '生成决策'
                                })
                                
                                # 提取建议
                                recommendations = event_item.get('recommendations', [])
                                for i, rec in enumerate(recommendations):
                                    sub_node_id = f"{base_node_id}_rec_{i}"
                                    rec_name = rec[:15] + '...' if len(rec) > 15 else rec
                                    nodes[sub_node_id] = {
                                        'id': sub_node_id,
                                        'name': rec_name,
                                        'label': 'Info',
                                        'properties': {'完整建议': rec},
                                        'category': 4
                                    }
                                    links.append({
                                        'source': sub_node_id,
                                        'target': base_node_id,
                                        'name': '建议'
                                    })
                        
            except Exception as e:
                print(f"Error reading event file: {e}")
                # 事件读取失败不影响主图谱显示
                pass

    return JsonResponse({
        'nodes': list(nodes.values()),
        'links': links
    })
