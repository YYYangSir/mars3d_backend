from django.http import JsonResponse
import os
import json
from django.views.decorators.csrf import csrf_exempt
import logging
import re
import glob
from datetime import datetime

logger = logging.getLogger(__name__)

@csrf_exempt
def get_events(request):
    """
    从RZtest目录读取所有事件文件夹，提取事件数据和对应图像
    返回格式化的事件列表给前端
    """
    logger.info("获取事件数据请求")
    
    try:
        # 基础路径
        base_path = "/home/sdc/yangziyan/mars3d-vue-project-master/RZtest"
        events = []
        event_id = 0
        
        # 查找所有事件文件夹
        event_dirs = glob.glob(os.path.join(base_path, "event_*"))
        
        # 按文件夹名称排序（数字顺序）
        event_dirs.sort(key=lambda x: int(re.search(r'event_(\d+)', x).group(1)))
        
        for event_dir in event_dirs:
            # 查找JSON文件
            json_files = glob.glob(os.path.join(event_dir, "*.json"))
            
            # 查找图像文件（分为普通图像和检测结果图像）
            all_images = glob.glob(os.path.join(event_dir, "*.jpg"))
            
            # 分离检测图像和原始图像
            detection_images = [img for img in all_images if "detection" in os.path.basename(img).lower()]
            original_images = [img for img in all_images if "detection" not in os.path.basename(img).lower()]
            
            # 对原始图像进行排序，确保显示顺序一致
            original_images.sort()
            
            if not json_files:
                logger.warning(f"文件夹 {event_dir} 中未找到JSON文件")
                continue
                
            # 只处理第一个JSON文件
            json_file = json_files[0]
            
            # 获取所有原图路径（支持多张图像）
            original_paths = []
            for original_path in original_images:
                original_relative_path = os.path.relpath(original_path, base_path)
                original_paths.append(original_relative_path)
            
            # 获取检测图像路径（如果有）
            detection_path = detection_images[0] if detection_images else None
            detection_relative_path = os.path.relpath(detection_path, base_path) if detection_path else None
            
            try:
                with open(json_file, "r", encoding="utf-8") as file:
                    data = json.load(file)
                    
                    # 提取各类型事件的信息
                    for event in data:
                        event_id += 1
                        
                        # 安全获取坐标
                        coords = event.get("coordinates") or {}
                        
                        # 公共字段
                        event_data = {
                            "id": event_id,
                            "label": event.get("type", "未知类型"),
                            "time": event.get("timestamp", "未知时间"),
                            "target": "",
                            "summary": "",
                            "source": event.get("source", "未指定"),
                            "imagePaths": original_paths,  # 修改为多张图像路径数组
                            "detectionImagePath": detection_relative_path,
                            "eventDir": os.path.basename(event_dir),
                            "longitude": coords.get("longitude") if isinstance(coords, dict) else None,
                            "latitude": coords.get("latitude") if isinstance(coords, dict) else None
                        }
                        
                        if event.get("type") == "Detection":
                            # 从检测事件中提取数据
                            target_objects = []
                            for det in event.get("detections", []):
                                if "object_type" in det:
                                    target_objects.append(det["object_type"])
                            
                            event_data["target"] = ", ".join(target_objects) if target_objects else "无目标信息"
                            # 优先使用text_content，如果没有则使用默认格式
                            if event.get("text_content"):
                                event_data["summary"] = event.get("text_content")
                            else:
                                event_data["summary"] = f"在坐标({event.get('coordinates', {}).get('longitude', 'N/A')}, {event.get('coordinates', {}).get('latitude', 'N/A')})处发现目标"
                        
                        elif event.get("type") == "Intelligence":
                            # 从情报事件中提取数据
                            event_data["target"] = event.get("entities_extracted", {}).get("location", "未知地点")
                            event_data["summary"] = event.get("text_content", "无内容")
                        
                        elif event.get("type") == "Decision from LLM":
                            # 从决策事件中提取数据
                            event_data["target"] = ", ".join(event.get("recommendations", ["无建议"]))
                            # 优先使用text_content，如果没有则使用默认格式
                            if event.get("text_content"):
                                event_data["summary"] = event.get("text_content")
                            else:
                                event_data["summary"] = event.get("decision", "无决策") + " (置信度: " + str(event.get("confidence_score", "N/A")) + ")"
                        
                        events.append(event_data)
            except Exception as e:
                logger.error(f"读取文件 {json_file} 时出错: {str(e)}")
                continue
        
        # 按时间倒序排序事件
        events.sort(key=lambda x: x.get("time", ""), reverse=True)
        
        # 返回结果
        res = {
            "events": events,
            "status": "OK",
            "message": f"成功读取{len(events)}个事件"
        }
        return JsonResponse(res)
    
    except Exception as e:
        logger.error(f"获取事件数据失败: {str(e)}")
        res = {
            "events": [],
            "status": "Error",
            "message": f"获取事件数据失败: {str(e)}"
        }
        return JsonResponse(res)

@csrf_exempt
def get_event_details(request):
    """
    获取特定事件的详细信息，包括坐标数据
    前端需要提供事件目录名称作为查询参数
    """
    logger.info("获取事件详细信息请求")
    
    event_dir = request.GET.get('eventDir')
    if not event_dir:
        return JsonResponse({
            "status": "Error",
            "message": "未提供事件目录参数"
        })
    
    try:
        # 基础路径
        base_path = "/home/sdc/yangziyan/mars3d-vue-project-master/RZtest"
        event_path = os.path.join(base_path, event_dir)
        
        # 确保目录存在
        if not os.path.isdir(event_path):
            return JsonResponse({
                "status": "Error",
                "message": f"事件目录 {event_dir} 不存在"
            })
        
        # 查找JSON文件
        json_files = glob.glob(os.path.join(event_path, "*.json"))
        
        if not json_files:
            return JsonResponse({
                "status": "Error",
                "message": f"在目录 {event_dir} 中未找到JSON文件"
            })
        
        # 读取第一个JSON文件
        json_file = json_files[0]
        
        with open(json_file, "r", encoding="utf-8") as file:
            event_data = json.load(file)
            
            # 返回完整事件数据
            return JsonResponse({
                "status": "OK",
                "eventData": event_data
            })
    
    except Exception as e:
        logger.error(f"获取事件详细信息失败: {str(e)}")
        return JsonResponse({
            "status": "Error",
            "message": f"获取事件详细信息失败: {str(e)}"
        })

@csrf_exempt
def get_target_info(request, target_name):
    """
    获取目标的详细信息和知识图谱（保持原有功能）
    """
    logger.info(f"获取目标信息请求: {target_name}")
    
    try:
        # 获取关键信息
        key_info = get_target_key_info(target_name)
        
        # 获取知识图谱
        knowledge_graph = load_target_knowledge_graph(target_name)
        
        response_data = {
            "name": target_name,
            "keyInfo": key_info,
            "knowledgeGraph": knowledge_graph,
            "timestamp": datetime.now().isoformat(),
            "status": "OK"
        }
        
        return JsonResponse(response_data)
        
    except Exception as e:
        logger.error(f"获取目标信息失败: {str(e)}")
        return JsonResponse({
            "error": f"获取目标信息失败: {str(e)}",
            "status": "error"
        }, status=500)

def get_target_key_info(target_name):
    """
    获取目标的关键信息
    
    Args:
        target_name (str): 目标名称
    
    Returns:
        dict: 目标的关键信息
    """
    target_info_map = {
        "HIMARS": {
            "武器类型": "高机动性多管火箭炮系统",
            "重量": "10.89吨",
            "机动速度": "86公里/小时",
            "操作人员": "3人",
            "装填时间": "5分钟",
            "瞄准时间": "16秒",
            "运输方式": "C-130运输机",
            "覆盖面积": "6万平方米",
            "制造商": "洛克希德·马丁公司",
            "服役状态": "现役"
        },
        "HF-2E": {
            "武器类型": "地对地导弹",
            "射程": "600-1000公里",
            "弹头类型": "常规高爆",
            "制导方式": "GPS+惯性导航",
            "发射平台": "陆基移动发射车",
            "研发国家": "台湾地区",
            "服役时间": "2008年",
            "导弹重量": "约1500公斤",
            "精度": "CEP<10米"
        }
    }
    
    return target_info_map.get(target_name, {})

def load_target_knowledge_graph(target_name):
    """
    从Graph文件夹中加载目标的知识图谱数据
    
    Args:
        target_name (str): 目标名称，如'HIMARS'、'HF-2E'等
    
    Returns:
        list: 包含知识图谱数据的列表
    """
    try:
        # 构建知识图谱文件路径
        graph_file_path = f"/home/sdc/chenpengzhou/model_train_sys/Graph/{target_name}.json"
        
        if os.path.exists(graph_file_path):
            with open(graph_file_path, "r", encoding="utf-8") as f:
                graph_data = json.load(f)
            
            logger.info(f"成功加载{target_name}的知识图谱，包含{len(graph_data)}个路径")
            return graph_data
        else:
            logger.warning(f"未找到{target_name}的知识图谱文件: {graph_file_path}")
            # 尝试寻找其他可能的文件名格式
            alternative_paths = [
                f"/home/sdc/chenpengzhou/model_train_sys/Graph/{target_name.lower()}.json",
                f"/home/sdc/chenpengzhou/model_train_sys/Graph/{target_name.upper()}.json",
                f"/home/sdc/chenpengzhou/model_train_sys/Graph/{target_name.replace('-', '_')}.json"
            ]
            
            for alt_path in alternative_paths:
                if os.path.exists(alt_path):
                    with open(alt_path, "r", encoding="utf-8") as f:
                        graph_data = json.load(f)
                    logger.info(f"在备选路径找到{target_name}的知识图谱: {alt_path}")
                    return graph_data
            
            return []
            
    except Exception as e:
        logger.error(f"加载知识图谱时出错: {str(e)}")
        return []
            
            
    except Exception as e:
        logger.error(f"加载知识图谱时出错: {str(e)}")
        return []
