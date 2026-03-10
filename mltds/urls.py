from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import (views, eventadd)
from . import LLM_dialogue  
from . import target_detail  # 新增目标详情模块
from . import knowledge_graph_view # 新增知识图谱模块

urlpatterns = [
    path('file-test/', views.judge, name='file_test'),
    path('event-add/', eventadd.get_events, name='get_events'),
    path('event-detail/', eventadd.get_event_details, name='get_event_details'),
    path('llm-dialogue/', LLM_dialogue.llm_dialogue, name='llm_dialogue'),
    path('llm-models/', LLM_dialogue.list_models, name='list_models'),
    path('llm-preload/', LLM_dialogue.preload_model, name='preload_model'),
    path('target-info/<str:target_name>/', eventadd.get_target_info, name='get_target_info'),
    path('target-detail/<str:target_name>/', target_detail.get_target_detail, name='get_target_detail'),  # 新增接口
    path('knowledge-graph/generate/', knowledge_graph_view.generate_knowledge_graph, name='generate_knowledge_graph'), # 新增知识图谱生成接口
]

# 添加对RZtest文件夹的静态文件服务
urlpatterns += static('/RZtest/', document_root='/home/sdc/yangziyan/mars3d-vue-project-master/RZtest/')
# 添加对knowledge_graph文件夹的静态文件服务
urlpatterns += static('/knowledge_graph/', document_root='/home/sdc/yangziyan/mars3d-vue-project-master/knowledge_graph/')
