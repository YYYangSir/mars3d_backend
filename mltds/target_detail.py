from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import os
import json
import logging

logger = logging.getLogger(__name__)

@csrf_exempt
def get_target_detail(request, target_name):
    """
    获取目标的详细信息，包括简介和图像路径
    
    Args:
        target_name (str): 目标名称，如'HIMARS'、'HF-2E'等
    
    Returns:
        JSON: 包含目标简介信息和图像路径的响应
    """
    logger.info(f"获取目标详细信息请求: {target_name}")
    
    try:
        # 基础路径 - 修改为knowledge_graph目录
        base_path = "/home/sdc/yangziyan/mars3d-vue-project-master/knowledge_graph"
        target_folder = os.path.join(base_path, target_name)
        
        if not os.path.exists(target_folder):
            logger.warning(f"目标文件夹不存在: {target_folder}")
            return JsonResponse({
                "status": "Error",
                "message": f"目标 {target_name} 的资源文件夹不存在"
            })
        
        # 读取简介信息
        intro_file = os.path.join(target_folder, "intro.json")
        intro_data = {}
        
        if os.path.exists(intro_file):
            try:
                with open(intro_file, "r", encoding="utf-8") as f:
                    intro_data = json.load(f)
                logger.info(f"成功加载 {target_name} 的简介信息")
            except Exception as e:
                logger.error(f"读取简介文件失败: {str(e)}")
                intro_data = {"error": "简介信息读取失败"}
        else:
            logger.warning(f"简介文件不存在: {intro_file}")
            intro_data = {"message": "暂无简介信息"}
        
        # 查找图像文件
        target_image = None
        graph_image = None
        
        # 查找真实影像文件（.jpg格式）
        target_image_path = os.path.join(target_folder, f"{target_name}.jpg")
        if os.path.exists(target_image_path):
            target_image = f"knowledge_graph/{target_name}/{target_name}.jpg"
            logger.info(f"找到真实影像: {target_image}")
        else:
            logger.warning(f"真实影像文件不存在: {target_image_path}")
        
        # 查找知识图谱影像文件（_graph.png格式）
        graph_image_path = os.path.join(target_folder, f"{target_name}_graph.png")
        if os.path.exists(graph_image_path):
            graph_image = f"knowledge_graph/{target_name}/{target_name}_graph.png"
            logger.info(f"找到知识图谱影像: {graph_image}")
        else:
            logger.warning(f"知识图谱影像文件不存在: {graph_image_path}")
        
        # 构建响应数据
        response_data = {
            "name": target_name,
            "introduction": intro_data,
            "targetImage": target_image,
            "graphImage": graph_image,
            "status": "OK"
        }
        
        logger.info(f"成功获取 {target_name} 的详细信息 - 真实影像: {bool(target_image)}, 知识图谱: {bool(graph_image)}, 简介项目数: {len(intro_data)}")
        return JsonResponse(response_data)
        
    except Exception as e:
        logger.error(f"获取目标详细信息失败: {str(e)}")
        return JsonResponse({
            "error": f"获取目标详细信息失败: {str(e)}",
            "status": "Error"
        }, status=500)
