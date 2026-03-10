from django.db import models
from django.utils import timezone
# Create your models here.
# models文件里写数据表，每个数据表是一个类

# 抽象表（基类）,包含一些共同的属性,makemigrations时不会创建该表
class BaseModel(models.Model):
    id = models.AutoField(primary_key=True)
    create_time = models.DateTimeField(default=timezone.now)
    update_time = models.DateTimeField(default=timezone.now)
    class meta:
        abstract = True

# 继承基类有个问题就是所有表是同一个主键计数，所以改为不继承基类
# 用户表
class User(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=30, null=False)
    password = models.CharField(max_length=100)
    authority = models.IntegerField(default=0)
    last_login_time = models.DateTimeField(blank=True, null=True)
    is_deleted = models.IntegerField(default=0)
    create_time = models.DateTimeField(default=timezone.now)
    update_time = models.DateTimeField(default=timezone.now)
    # 联合主键设置，以适应软删除需求
    class Meta:
        unique_together = (("name", "is_deleted"),)

# 任务表
class Task(models.Model):
    id = models.AutoField(primary_key=True)
    # 任务唯一标识/任务号：由外部系统提供
    identifier = models.CharField(max_length=100)
    # 任务名：如“亚米光学目标检测”
    name = models.CharField(max_length=100, default='default')
    # 任务种类:如目标检测/关联
    # [detection, relation, detection_train, class_train, transformation]
    category = models.CharField(max_length=100, default='detection')
    # 状态:[STARTED,SUCCESS,FAILURE,PENDING]
    status = models.CharField(max_length=100, default='PENDING')
    # 任务对应的检测图片名
    detection_filename = models.CharField(max_length=100, default="default")
    # 进度:百分比
    progress = models.FloatField(max_length=4, default=0)
    # 任务优先级
    priority = models.IntegerField(default=0)
    # 具体信息:如正在检测xx图
    info = models.CharField(max_length=100, default='任务等待中')
    # AsyncResult的编号（celery）
    code = models.CharField(max_length=100, null=True)
    # 执行任务的用户
    task_user = models.ForeignKey(User, on_delete=models.CASCADE)
    # 任务是否已确认
    parent_task_id = models.IntegerField(default=-1)
    is_confirmed = models.BooleanField(default=False)
    create_time = models.DateTimeField(default=timezone.now)
    update_time = models.DateTimeField(default=timezone.now)
    is_deleted = models.IntegerField(default=0)

# 原始图像信息表
class ImageInfo(models.Model):
    id = models.AutoField(primary_key=True)
    # 图像名称
    filename = models.CharField(max_length=100)
    # 左上角经纬度
    latitude = models.FloatField(default=0.0)
    longitude = models.FloatField(default=0)
    # 宽度、高度、空间分辨率、光谱数、传感器类型、存储路径
    image_width = models.IntegerField(default=0)
    image_height = models.IntegerField(default=0)
    spatial_resolution = models.FloatField(default=0.0)
    image_bands = models.IntegerField(default=0)
    image_type = models.CharField(max_length=100, default='optical')
    # 卫星名
    sat_type = models.CharField(max_length=20, default = 'JB12')
    # 传感器类型
    sensor_type = models.CharField(max_length=20, default = 'JB12')
    # 图像存储路径
    path = models.CharField(max_length=100)
    # 拍摄时间
    observation_time = models.DateTimeField(default=timezone.now)
    # 产品生产时间
    product_time = models.DateTimeField(default=timezone.now)
    # 检测时间
    detected_time = models.DateTimeField(null=True)

    # 投影坐标
    projected_coordinate_x = models.FloatField(default=0.0)
    projected_coordinate_y = models.FloatField(default=0.0)

    create_time = models.DateTimeField(default=timezone.now)
    update_time = models.DateTimeField(default=timezone.now)
    # 是否已检测
    is_detected = models.BooleanField(default=False)
    # 是否已处理（样本处理）
    is_processed = models.BooleanField(default=False)
    # 是否已删除
    is_deleted = models.IntegerField(default=0)

    # 对应任务
    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name='image_infos')
    class Meta:
        unique_together =(('filename','is_deleted'),)

# 检测结果（目标信息）表
class ObjectInfo(models.Model):
    id = models.AutoField(primary_key=True)
    # 所属原图像
    image = models.ForeignKey(ImageInfo, on_delete=models.CASCADE, related_name='object_infos')
    # 置信度
    confidence = models.FloatField(default=0.0)
    # 舰种
    classname = models.CharField(max_length=10)
    # 舰级
    typename = models.CharField(max_length=10)
    # 舷号
    ship_number = models.CharField(max_length=10, blank=True, null=True)
    # 检测时间
    detected_time = models.DateTimeField(default=timezone.now)
    # 中心坐标
    image_center_x = models.IntegerField(default=0)
    image_center_y = models.IntegerField(default=0)
    # 中心经纬度
    geo_center_longitude = models.FloatField(default=0.0)
    geo_center_latitude = models.FloatField(default=0.0)
    # bbox四个角对应的原图像横纵坐标
    bbox_p1_x = models.IntegerField(default=0)
    bbox_p1_y = models.IntegerField(default=0)
    bbox_p2_x = models.IntegerField(default=0)
    bbox_p2_y = models.IntegerField(default=0)
    bbox_p3_x = models.IntegerField(default=0)
    bbox_p3_y = models.IntegerField(default=0)
    bbox_p4_x = models.IntegerField(default=0)
    bbox_p4_y = models.IntegerField(default=0)
    # geo_bbox四个角对应的原图像横纵坐标
    geo_bbox_p1_x = models.FloatField(default=0.0)
    geo_bbox_p1_y = models.FloatField(default=0.0)
    geo_bbox_p2_x = models.FloatField(default=0.0)
    geo_bbox_p2_y = models.FloatField(default=0.0)
    geo_bbox_p3_x = models.FloatField(default=0.0)
    geo_bbox_p3_y = models.FloatField(default=0.0)
    geo_bbox_p4_x = models.FloatField(default=0.0)
    geo_bbox_p4_y = models.FloatField(default=0.0)
    # 目标切片保存路径
    target_slice_path = models.CharField(max_length=200)
    # 固定目标切片保存路径
    fix_target_slice_path = models.CharField(max_length=200)
    # 区域切片保存路径
    area_slice_path = models.CharField(max_length=200)
    # 对应任务
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='object_infos')
    
    create_time = models.DateTimeField(default=timezone.now)
    update_time = models.DateTimeField(default=timezone.now)
    is_deleted = models.IntegerField(default=0)
    
# 样本信息表
class SampleInfo(models.Model):
    id = models.AutoField(primary_key=True)
    # 样本存放的文件夹地址路径
    path = models.CharField(max_length=200)
    # 检测样本图像数量
    detection_image_number = models.IntegerField(default=0)
    # 检测样本目标数量
    detection_object_number = models.IntegerField(default=0)
    # 分类样本图像数量
    classification_image_number = models.IntegerField(default=0)
    # 分类样本目标数量
    classification_object_number = models.IntegerField(default=0)
    # 样本是否均衡
    is_balance = models.BooleanField(default=False)
    # 是否已用于训练
    is_trained = models.BooleanField(default=False)
    # 对应任务
    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name='sample_infos')
    # 所属原图像
    image = models.ForeignKey(
        ImageInfo, on_delete=models.CASCADE, related_name='sample_infos')
    # 用于训练的时间
    train_time = models.DateTimeField(null=True)

    create_time = models.DateTimeField(default=timezone.now)
    update_time = models.DateTimeField(default=timezone.now)
    is_deleted = models.IntegerField(default=0)

# 全球XX目标信息
class GlobalObjectInfo(models.Model):
    id = models.AutoField(primary_key=True)
    # 舰种
    classname = models.CharField(max_length=10)
    # 舰级
    typename = models.CharField(max_length=10)
    # 国家/地区
    nation = models.CharField(max_length=10)
    # 舰名
    ship_name = models.CharField(max_length=20)
    # 舷号
    ship_number = models.CharField(max_length=10)
    # 装备
    equipment = models.CharField(max_length=100)
    # 动力种类
    power = models.CharField(max_length=20)
    # 检测方法
    detection_method = models.CharField(max_length=20)
    # 舰队组成
    organization = models.CharField(max_length=200)
    # 其他信息
    other_info = models.CharField(max_length=200, null=True)
    # 示例图像路径
    example_path = models.CharField(max_length=200)
    # 速度
    speed = models.FloatField(default=0.0)

    create_time = models.DateTimeField(default=timezone.now)
    update_time = models.DateTimeField(default=timezone.now)
    is_deleted = models.IntegerField(default=0)

    class Meta:
        unique_together = (("ship_name", "is_deleted"), ("ship_number", "is_deleted"),)


# 历史活动信息
class HistoryActivityInfo(models.Model):
    id = models.AutoField(primary_key=True)
    # 舰种
    classname = models.CharField(max_length=10)
    # 舰级
    typename = models.CharField(max_length=10)
    # 舷号
    ship_number = models.CharField(max_length=10)
    # 出现时间
    show_up_time = models.DateTimeField(default=timezone.now)
    # 经度
    longitude = models.FloatField(default=0.0)
    # 纬度
    latitude = models.FloatField(default=0.0)
    # 事件
    event = models.CharField(max_length=1000)
    # 速度
    speed = models.FloatField(default=0)

    create_time = models.DateTimeField(default=timezone.now)
    update_time = models.DateTimeField(default=timezone.now)
    is_deleted = models.IntegerField(default=0)
