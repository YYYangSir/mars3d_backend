from django.contrib.auth.hashers import make_password, check_password
from django.forms.models import model_to_dict
from .models import BaseModel, User, Task, ImageInfo, ObjectInfo, SampleInfo, GlobalObjectInfo, HistoryActivityInfo
from datetime import datetime
import math
import json
import numpy as np
from django.db import connection

from django.db import connection

EARTH_RADIUS = 6378.137  # 地球半径(kilometer)


def calculate_dist(lon_1, lat_1, lon_2, lat_2):
    radLat1 = math.radians(lat_1)
    radLat2 = math.radians(lat_2)
    radLon1 = math.radians(lon_1)
    radLon2 = math.radians(lon_2)

    a = radLat1 - radLat2
    b = radLon1 - radLon2
    s = 2 * math.asin(math.sqrt(
        math.pow(math.sin(a / 2), 2) + math.cos(radLat1) * math.cos(radLat2) * math.pow(math.sin(b / 2),
                                                                                        2))) * EARTH_RADIUS
    return s


def delta_hours(time1, time2):
    if time1 > time2:
        delta_t = time1 - time2
    else:
        delta_t = time2 - time1
    hours = delta_t.days * 24 + delta_t.seconds / 3600 + 1
    return hours


# 数据库操作类接口
class BaseDao:

    # 初始选择数据表
    def __init__(self, model, save_bulk_size=1):
        self.model = model
        self.save_bulk_size = save_bulk_size
        self.cursor = connection.cursor()

        # 获取数据表中的所有字段名以及该字段null属性

    def get_all_fields(self):
        fds = {}
        for fd in self.model._meta.fields:
            fds[fd.name] = [fd.null, fd.default]
        return fds

    # 创建一条数据表数据
    def create(self, param: dict):
        # 补充可能缺失的字段
        param['is_deleted'] = 0
        if 'create_time' not in param:
            param['create_time'] = datetime.now()
        if 'update_time' not in param:
            param['update_time'] = datetime.now()
        # 排除数据库中不存在的字段
        param = exclude_dict_keys(input_dict=param, fds=self.get_all_fields())
        # 排除字典中为空的键值
        # param = exclude_empty_keys(input_dict=param)
        param = empty_string_to_none(input_dict=param)
        # nfl = nec_field_loss(input_dict=param, fds=self.get_all_fields())
        # if nfl:
        #    raise RuntimeError('必填字段缺失！')
        obj = self.model(**param)
        return obj

    # 向数据表中插入一条数据
    def save(self, obj):
        if obj is None:
            return False
        obj.save()
        return True

    # 向数据表中批量插入数据
    def save_bulk(self, objs):
        if len(objs) == 0:
            return False
        self.model.objects.bulk_create(objs, bulk_size=self.save_bulk_size)

    # 数据硬删除
    def delete(self, obj):
        if obj is None:
            return False
        obj.delete()
        return True

    # 批量数据硬删除
    def delete_bulk(self, objs):
        if len(objs) == 0:
            return False
        for obj in objs:
            self.delete(obj)
        return True

    # 带条件批量数据硬删除
    def delete_bulk_by_query(self, filter_kw: dict = {}, exclude_kw: dict = {}):
        filter_kw = exclude_dict_keys(filter_kw, self.get_all_fields())
        filter_kw = exclude_empty_keys(input_dict=filter_kw)
        exclude_kw = exclude_dict_keys(exclude_kw, self.get_all_fields())
        exclude_kw = exclude_empty_keys(input_dict=exclude_kw)
        self.model.objects.fiter(**filter_kw).exlude(**exclude_kw).delete()
        return True

    # 软删除
    def delete_by_fake(self, obj):
        if obj is None:
            return False
        obj.is_deleted = obj.id
        self.save(obj)
        return True

    # 批量软删除
    def delete_by_fake_bulk(self, objs):

        if len(objs) == 0:
            return False
        for obj in objs:
            self.delete_by_fake(obj)
        return True

    # 带条件批量修改
    def update_bulk_by_query(self, filter_kw: dict = {}, exclude_kw: dict = {}, newattrs_kw: dict = {}):
        # 向查询条件中加入没有被软删除的条件
        if 'is_deleted' not in filter_kw.keys():
            filter_kw['is_deleted'] = 0
        filter_kw = exclude_dict_keys(filter_kw, self.get_all_fields())
        filter_kw = exclude_empty_keys(input_dict=filter_kw)
        exclude_kw = exclude_dict_keys(exclude_kw, self.get_all_fields())
        exclude_kw = exclude_empty_keys(input_dict=exclude_kw)
        newattrs_kw = exclude_dict_keys(newattrs_kw, self.get_all_fields())
        self.model.objects.filter(**filter_kw).exclude(**exclude_kw).update(**newattrs_kw)
        return True

    # 带条件查找数据
    def find_queryset(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys: list = []):
        # 向查询条件中加入没有被软删除的条件

        if 'is_deleted' not in filter_kw.keys():
            filter_kw['is_deleted'] = 0
        filter_kw = exclude_empty_keys(input_dict=filter_kw)
        exclude_kw = exclude_dict_keys(exclude_kw, self.get_all_fields())
        exclude_kw = exclude_empty_keys(input_dict=exclude_kw)
        qs = self.model.objects.filter(**filter_kw).exclude(**exclude_kw)
        if len(order_bys) != 0:
            qs = qs.order_by(*order_bys)
        return qs

    # 获取一条满足条件的数据
    def find_one(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys: list = []):
        return self.find_queryset(filter_kw=filter_kw, exclude_kw=exclude_kw, order_bys=order_bys).first()

    # 获取所有满足条件的数据
    def find_all(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys: list = []):
        return self.find_queryset(filter_kw=filter_kw, exclude_kw=exclude_kw, order_bys=order_bys).all()


    # 处理条件sql语句 生成 whrer *=* and *=*
    def create_condtion_sql(self, filter_kw):
        condition_str = ' '
        if len(filter_kw.keys()) != 0:
            for key in filter_kw.keys():
                # 对名称进行模糊搜索
                if 'filename' in key:
                    condition_str += str(key) + ' like \'%' + filter_kw[key] + '%\' and '
                elif 'identifier' in key:
                    condition_str += str(key) + ' like \'%' + filter_kw[key] + '%\' and '
                # 对于时间一般都是范围搜索
                elif '__gte' in key or '__lte' in key:
                    if 'time' in key:
                        # 返回的时间前面是不带0的，例如2021-5-10 0:0:0,需要转成2021-05-10 00:00:00
                        datetime_time = datetime.strptime(filter_kw[key], '%Y-%m-%d %H:%M:%S')
                        range_str = datetime_time.strftime('%Y-%m-%d %H:%M:%S')
                    else:
                        range_str = str(filter_kw[key])
                    basename = key.split('__')[0]
                    if '__gte' in key:
                        condition_str += basename + ' >= \'' + range_str + '\' and '
                    elif '__lte' in key:
                        condition_str += basename + ' <= \'' + range_str + '\' and '

                elif isinstance(filter_kw[key], str):
                    condition_str += str(key) + '=\'' + filter_kw[key] + '\' and '
                else:
                    condition_str += str(key) + '=' + str(filter_kw[key]) + ' and '
            condition_str = ' where ' + condition_str[:-4] + ' '

        return condition_str

    # 生成排序sql语句
    def create_order_sql(self, order_bys, table_name):
        order_by_str = ''
        if len(order_bys) == 0:
            order_by_str = ' id DESC '
        else:
            for order_key in order_bys:
                if order_key[0] == '-':
                    order_by_str += '{}.{} DESC,'.format(table_name, order_key[1:])
                else:
                    order_by_str +='{}.{} ASC,'.format(table_name, order_key)
            order_by_str = order_by_str[:-1] + ' '
        return  order_by_str


    # 分页查询
    def find_page(self, filter_kw, page, num_per_pages, order_bys, table_name, select_str=None):

        if 'is_deleted' not in filter_kw.keys() and '{}.is_deleted'.format(table_name) not in filter_kw.keys():
            filter_kw['is_deleted'] = 0
        filter_kw = exclude_empty_and_none(filter_kw)

        # 如果select_str是None，那么就不需要连表查询
        if select_str is None:
            select_str = 'select * from {} '.format(table_name)
            count_str = 'select count(id) from {}'.format(table_name)
        else:
            count_str = select_str.replace("{}.*".format(table_name), "count({}.id)".format(table_name))
        # 处理where条件语句
        # condition_str的目标格式 where id=3 and classname='xxx'
        condition_str = self.create_condtion_sql(filter_kw)
        # 处理页数
        # page_str的目标格式 limit 20 offset 0  从0开始的20个
        page_str = ' LIMIT ' +  str(num_per_pages) + ' OFFSET ' + str((page-1) * num_per_pages)
        # 处理排序
        # order_by_str的目标格式 id DESC, classname ASC
        order_by_str = self.create_order_sql(order_bys, table_name)

        object_pages = self.model.objects.raw('{} {}  order by {} {}'.format(select_str, condition_str, order_by_str, page_str))

        # print('{} {} group by {}.id order by {} {}'.format(select_str, condition_str, table_name, order_by_str, page_str))
        # print('{} {} {}'.format(count_str, table_name, condition_str))

        # # 计算查询的总数，以供分页时显示页数
        self.cursor.execute('{} {}'.format(count_str, condition_str))
        rows = self.cursor.fetchall()
        object_nums = rows[0][0]

        page_nums = np.ceil(object_nums / num_per_pages)
        return object_pages, page_nums

    # 满足条件的数据是否存在
    def is_exists(self, filter_kw: dict = {}, exclude_kw: dict = {}):
        filter_kw = exclude_dict_keys(filter_kw, self.get_all_fields())
        filter_kw = exclude_empty_keys(input_dict=filter_kw)
        exclude_kw = exclude_dict_keys(exclude_kw, self.get_all_fields())
        exclude_kw = exclude_empty_keys(input_dict=exclude_kw)
        return self.model.objects.filter(**filter_kw).exclude(**exclude_kw).exists()

    # 满足条件的数据一共有多少条
    def get_count(self, filter_kw: dict = {}, exclude_kw: dict = {}):
        filter_kw = exclude_dict_keys(filter_kw, self.get_all_fields())
        filter_kw = exclude_empty_keys(input_dict=filter_kw)
        exclude_kw = exclude_dict_keys(exclude_kw, self.get_all_fields())
        exclude_kw = exclude_empty_keys(input_dict=exclude_kw)
        return self.model.objects.filter(**filter_kw).exclude(**exclude_kw).count()


# 用户表接口，继承自BaseDao
class UserDao(BaseDao):

    def __init__(self, save_bulk_size=1):
        super(UserDao, self).__init__(User, save_bulk_size)
        self.table_name = 'mltds_user'

    # 重写基类的create方法
    def create(self, param: dict):
        # 对密码进行加密
        # param['password'] = make_password(param['password'])
        user = super().create(param)
        return user

    def check_password(self, name, password):
        user = self.find_one(dict(name=name))
        if user is None:
            return False
        # 数据库中已加密的密码
        stored_password = user.password
        # 未加密
        if password == stored_password:
            return True
        # 第一个参数为明文，第二个参数为密文
        # if check_password(password=password, encoded=stored_password):
        #     return True
        return False

    def find_page(self, filter_kw, page, num_per_pages, order_bys):

        filter_kw = exclude_empty_and_none(filter_kw)
        select_str = None
        new_filter_kw = {}
        # 由于可能会涉及到连表查询，所有前面得带表名
        print(new_filter_kw)
        for key in filter_kw.keys():
            if key == 'user_id':
                new_filter_kw['{}.{}'.format('mltds_user', 'id')] = filter_kw[key]
            else:
                new_filter_kw['{}.{}'.format(self.table_name, key)] = filter_kw[key]
        filter_kw = new_filter_kw
        # 删除是必带的
        if '{}.is_deleted'.format(self.table_name) not in filter_kw:
            filter_kw['{}.is_deleted'.format(self.table_name)] = 0

        select_str = 'select mltds_user.* from mltds_user '

        return super().find_page(filter_kw, page, num_per_pages, order_bys, self.table_name, select_str)


# 图像信息表接口，继承自BaseDao
class ImageInfoDao(BaseDao):

    def __init__(self, save_bulk_size=1):
        super(ImageInfoDao, self).__init__(ImageInfo, save_bulk_size)
        self.object_info_dao = ObjectInfoDao()
        self.table_name = 'mltds_imageinfo'

    def create(self, param: dict):
        # 补充可能缺失的必填字段
        # 当缺失以下两个字段时，默认为False
        if 'is_detected' not in param:
            param['is_detected'] = False
        if 'is_processed' not in param:
            param['is_processed'] = False
        obj = super().create(param)
        return obj

    # 存在外键，需要调整键值
    def find_queryset(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys: list = []):
        if 'identifier' in filter_kw:
            if filter_kw['identifier'] is not None:
                identifier = filter_kw['identifier']
                task_dao = TaskDao()
                task = task_dao.find_one(filter_kw=dict(identifier=identifier))
                filter_kw.pop('identifier')
                filter_kw['task'] = task

        return super().find_queryset(filter_kw, exclude_kw, order_bys)

    def find_page(self, filter_kw, page, num_per_pages, order_bys):

        filter_kw = exclude_empty_and_none(filter_kw)
        select_str = None
        new_filter_kw = {}
        # 由于可能会涉及到连表查询，所有前面得带表名
        for key in filter_kw.keys():
            if key == 'identifier':
                new_filter_kw['{}.{}'.format('mltds_task', key)] = filter_kw[key]
            else:
                new_filter_kw['{}.{}'.format(self.table_name, key)] = filter_kw[key]
        filter_kw = new_filter_kw
        # 删除是必带的
        if '{}.is_deleted'.format(self.table_name) not in filter_kw:
            filter_kw['{}.is_deleted'.format(self.table_name)] = 0

        if 'mltds_task.identifier' in filter_kw.keys():
            select_str = 'select mltds_imageinfo.* from mltds_imageinfo inner join mltds_task on mltds_imageinfo.task_id = mltds_task.id and mltds_task.is_deleted={} ' \
                .format(filter_kw['{}.is_deleted'.format(self.table_name)])


        return super().find_page(filter_kw, page, num_per_pages, order_bys, self.table_name, select_str)

    # 由于ImageInfo表与ObjectInfo以及SampleInfo表关联，重写软删除方法
    def delete_by_fake(self, image_info):
        if image_info is None:
            return False
        # 先删除ImageInfo
        super().delete_by_fake(image_info)
        # 删除通过外键链到ImageInfo的数据
        object_info_dao = ObjectInfoDao()
        sample_info_dao = SampleInfoDao()
        object_infos = image_info.object_infos.all()
        sample_infos = image_info.sample_infos.all()
        object_info_dao.delete_by_fake_bulk(object_infos)
        sample_info_dao.delete_by_fake_bulk(sample_infos)
        return True

    # 获取图像信息的dict, 以及每一张图像的检测结果
    def get_detection_dict(self, image_infos):
        # 输出形式为dict

        output = {}
        for image_info in image_infos:
            # 图像信息转换为dict
            image_info_dict = model_to_dict(image_info)
            print('image to dict:', image_info_dict)
            # 根据图像获取其对应的检测结果
            object_infos = self.object_info_dao.get_object_info_dict_list(filter_kw=dict(image=image_info))
            if len(object_infos) == 0:
                image_info_dict['is_detected'] = False
            else:
                image_info_dict['is_detected'] = True
            output[image_info.filename] = dict(image_info=image_info_dict, object_infos=object_infos)
        return output

    # 关联时所使用的接口
    # 根据目标的id获取包含所有同类目标的图像信息dict
    def get_same_class_detection_images_by_object_id(self, object_id):
        object_info = self.object_info_dao.find_one(filter_kw=dict(id=object_id))
        classname = object_info.classname
        # 同类目标
        same_class_object_infos = self.object_info_dao.find_all(filter_kw=dict(classname=classname))
        image_infos = set()
        for object_info in same_class_object_infos:
            image_infos.add(object_info.image)
        return self.get_detection_dict(image_infos)

    # 根据任务的id获取包含该任务检测结果的图像信息dict
    def get_detection_images_by_task_id(self, task_id):
        # 找到具有该task_id的所有目标信息
        same_task_id_object_infos = self.object_info_dao.find_all(filter_kw=dict(task_id=task_id))
        image_infos = set()
        if same_task_id_object_infos is None:
            return self.get_detection_dict(image_infos)
        for object_info in same_task_id_object_infos:
            image_infos.add(object_info.image)
        return self.get_detection_dict(image_infos)

    # 保存检测时的结果
    def save_detection_infos(self, detection_result: dict,current_task_id: int):
        for filename in detection_result.keys():
            image_info = self.find_one(filter_kw=dict(filename=filename))
            if image_info is not None:
                self.delete_by_fake(image_info)
            image_info_dict = detection_result[filename]['image_info']
            exclude_dict_keys(image_info_dict, self.get_all_fields())
            new_image_info = self.create(image_info_dict)
            self.save(new_image_info)
            print("new_image_info:", new_image_info)

            for obj_info in detection_result[filename]['object_infos']:
                # obj_info_to_save为待保存的目标检测结果字典
                obj_info_to_save = obj_info
                obj_info_to_save['image'] = new_image_info
                obj_info_to_save['image_center_x'] = obj_info_to_save['image_center'][0]
                obj_info_to_save['image_center_y'] = obj_info_to_save['image_center'][1]
                obj_info_to_save['bbox_p1_x'] = int(obj_info_to_save['bbox'][0])
                obj_info_to_save['bbox_p1_y'] = int(obj_info_to_save['bbox'][1])
                obj_info_to_save['bbox_p2_x'] = int(obj_info_to_save['bbox'][2])
                obj_info_to_save['bbox_p2_y'] = int(obj_info_to_save['bbox'][3])
                obj_info_to_save['bbox_p3_x'] = int(obj_info_to_save['bbox'][4])
                obj_info_to_save['bbox_p3_y'] = int(obj_info_to_save['bbox'][5])
                obj_info_to_save['bbox_p4_x'] = int(obj_info_to_save['bbox'][6])
                obj_info_to_save['bbox_p4_y'] = int(obj_info_to_save['bbox'][7])
                obj_info_to_save['geo_bbox_p1_x'] = obj_info_to_save['geo_bbox'][0]
                obj_info_to_save['geo_bbox_p1_y'] = obj_info_to_save['geo_bbox'][1]
                obj_info_to_save['geo_bbox_p2_x'] = obj_info_to_save['geo_bbox'][2]
                obj_info_to_save['geo_bbox_p2_y'] = obj_info_to_save['geo_bbox'][3]
                obj_info_to_save['geo_bbox_p3_x'] = obj_info_to_save['geo_bbox'][4]
                obj_info_to_save['geo_bbox_p3_y'] = obj_info_to_save['geo_bbox'][5]
                obj_info_to_save['geo_bbox_p4_x'] = obj_info_to_save['geo_bbox'][6]
                obj_info_to_save['geo_bbox_p4_y'] = obj_info_to_save['geo_bbox'][7]
                obj_info_to_save['geo_center_longitude'] = obj_info_to_save['geo_center'][0]
                obj_info_to_save['geo_center_latitude'] = obj_info_to_save['geo_center'][1]
                obj_info_to_save["task_id"]=current_task_id
                task_id = current_task_id #obj_info_to_save['task_id']
                task_dao = TaskDao()
                task = task_dao.find_one(filter_kw=dict(id=task_id))
                obj_info_to_save['task'] = task

                new_object_info = self.object_info_dao.create(obj_info_to_save)
                self.save(new_object_info)


# 样本信息表接口，继承自BaseDao
class SampleInfoDao(BaseDao):

    def __init__(self, save_bulk_size=1):
        super(SampleInfoDao, self).__init__(SampleInfo, save_bulk_size)
        self.image_info_dao = ImageInfoDao()
        self.table_name = 'mltds_sampleinfo'

    # 存在外键，需要调整键值
    def find_queryset(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys: list = []):
        if 'filename' in filter_kw:
            filename = filter_kw['filename']
            if filter_kw['filename'] is not None:
                image_info_dao = ImageInfoDao()
                image_info = image_info_dao.find_one(filter_kw=dict(filename=filename))
                filter_kw.pop('filename')
                filter_kw['image'] = image_info
        if 'identifier' in filter_kw:
            identifier = filter_kw['identifier']
            if filter_kw['identifier'] is not None:
                task_dao = TaskDao()
                task = task_dao.find_one(filter_kw=dict(identifier=identifier))
                filter_kw.pop('identifier')
                filter_kw['task'] = task

        return super().find_queryset(filter_kw, exclude_kw, order_bys)

    # 自动训练计数接口, threshold是样本计数阈值
    def auto_training_api(self, threshold_detection=0, threshold_classification=0):
        all_samples = self.find_all()
        dict_list = []  # 最终返回结果的列表
        max_sample_list = []  # 同样sat_type最多的样本列表
        # 哈希计数
        hash_dict = {}
        for sample in all_samples:
            if sample.is_trained == False:
                if sample.image.sat_type not in hash_dict:
                    hash_dict[sample.image.sat_type] = [sample.detection_object_number,
                                                        sample.classification_object_number]
                else:
                    hash_dict[sample.image.sat_type][0] += sample.detection_object_number
                    hash_dict[sample.image.sat_type][1] += sample.classification_object_number
        if hash_dict == {}:
            return []
        maximum_sat_type = list(hash_dict.keys())[0]
        for key in hash_dict.keys():
            if hash_dict[key][0] > hash_dict[maximum_sat_type][0]:
                maximum_sat_type = key
        if hash_dict[key][0] < threshold_detection or hash_dict[key][1] < threshold_classification:
            return dict_list  # 返回空表

        # 返回样本对象列表
        images = self.image_info_dao.find_all(dict(sat_type=maximum_sat_type))
        for image in images:
            for sample in image.sample_infos.all():
                if sample.is_trained == False:
                    max_sample_list.append(sample)

        for sample in max_sample_list:
            api_dict = model_to_dict(sample)
            image_info_dict = model_to_dict(sample.image)
            api_dict['image'] = image_info_dict
            dict_list.append(api_dict)
        return dict_list

    def find_page(self, filter_kw, page, num_per_pages, order_bys):
        return super().find_page(filter_kw, page, num_per_pages, order_bys, self.table_name)


# 检测结果信息表接口，继承自BaseDao
class ObjectInfoDao(BaseDao):

    def __init__(self, save_bulk_size=1):
        super(ObjectInfoDao, self).__init__(ObjectInfo, save_bulk_size)
        self.table_name = 'mltds_objectinfo'

    # # 存在外键，需要调整键值
    # def find_queryset(self, filter_kw: dict={}, exclude_kw: dict={}, order_bys: list=[]):
    #     if 'filename' in filter_kw:
    #         filename = filter_kw['filename']
    #         if filter_kw['filename'] is not None:
    #             image_info_dao = ImageInfoDao()
    #             image_info = image_info_dao.find_one(filter_kw=dict(filename=filename))
    #             filter_kw.pop('filename')
    #             filter_kw['image'] = image_info
    #     if 'identifier' in filter_kw:
    #         identifier = filter_kw['identifier']
    #         if filter_kw['identifier'] is not None:
    #             task_dao = TaskDao()
    #             task = task_dao.find_one(filter_kw=dict(identifier=identifier))
    #             filter_kw.pop('identifier')
    #             filter_kw['task'] = task
    #     print(filter_kw)
    #     return super().find_queryset(filter_kw, exclude_kw, order_bys)
    def find_queryset(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys: list = []):
        if 'filename' in filter_kw:
            filename = filter_kw['filename']
            if filter_kw['filename'] is not None:
                image_info_dao = ImageInfoDao()
                image_info = image_info_dao.find_one(filter_kw=dict(filename=filename))
                filter_kw.pop('filename')
                filter_kw['image'] = image_info
        obj_list = []
        if 'identifier' in filter_kw:
            identifier = filter_kw['identifier']
            if filter_kw['identifier'] is not None:
                filter_kw.pop('identifier')
                task_dao = TaskDao()
                tasks = task_dao.find_all(filter_kw=dict(identifier=identifier))
                if tasks is None:
                    filter_kw['task'] = None
                else:
                    for task in tasks:
                        filter_kw['task'] = task
                        objs = super().find_queryset(filter_kw, exclude_kw, order_bys).all()
                        for obj in objs:
                            obj_list.append(obj)
                    return obj_list

        # 如果没有identifier，就正常查询
        objs = super().find_queryset(filter_kw, exclude_kw, order_bys).all()
        # 将所有目标添加到数组里
        for obj in objs:
            obj_list.append(obj)
        return obj_list

        #         filter_kw['task'] = task
        # print(filter_kw)
        # return super().find_queryset(filter_kw, exclude_kw, order_bys)

    def find_all(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys: list = []):
        obj_list = self.find_queryset(filter_kw=filter_kw, exclude_kw=exclude_kw, order_bys=order_bys)
        if obj_list is None or len(obj_list) == 0:
            return None
        else:
            return obj_list

    def find_one(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys: list = []):
        obj_list = self.find_queryset(filter_kw=filter_kw, exclude_kw=exclude_kw, order_bys=order_bys)
        if obj_list is None or len(obj_list) == 0:
            return None
        else:
            return obj_list[0]

    def find_page(self, filter_kw, page, num_per_pages, order_bys):
        filter_kw = exclude_empty_and_none(filter_kw)
        select_str = None
        new_filter_kw = {}
        # 由于可能会涉及到连表查询，所有前面得带表名
        for key in filter_kw.keys():
            if key == 'filename':
                new_filter_kw['{}.{}'.format('mltds_imageinfo', key)] = filter_kw[key]
            elif key == 'identifier':
                new_filter_kw['{}.{}'.format('mltds_task', key)] = filter_kw[key]
            else:
                new_filter_kw['{}.{}'.format(self.table_name, key)] = filter_kw[key]
        filter_kw = new_filter_kw
        # 删除是必带的
        if '{}.is_deleted'.format(self.table_name) not in filter_kw:
            filter_kw['{}.is_deleted'.format(self.table_name)] = 0

        # 如果需要和imageinfo的filename的连表查询
        if 'mltds_imageinfo.filename' in filter_kw.keys():
            select_str = 'select mltds_objectinfo.* from mltds_objectinfo inner join mltds_imageinfo on mltds_objectinfo.image_id = mltds_imageinfo.id and mltds_imageinfo.is_deleted={} ' \
                .format(filter_kw['{}.is_deleted'.format(self.table_name)])

        # 如果需要和task的identifier进行连表查询
        if 'mltds_task.identifier' in filter_kw.keys():
            if select_str is None:
                select_str = 'select mltds_objectinfo.* from mltds_objectinfo inner join mltds_task on mltds_objectinfo.task_id = mltds_task.id and mltds_task.is_deleted={} ' \
                    .format(filter_kw['{}.is_deleted'.format(self.table_name)])
            else:
                select_str += 'inner join  mltds_task on mltds_task.id = mltds_objectinfo.task_id and mltds_task.is_deleted={}'.format(filter_kw['{}.is_deleted'.format(self.table_name)])

        return super().find_page(filter_kw, page, num_per_pages, order_bys, self.table_name, select_str)

    # 获取检测结果并整理为规定的dict形式
    def get_object_info_dict_list(self, filter_kw: dict = {}, exclude_kw: dict = {}, order_bys=[]):
        object_infos = self.find_queryset(filter_kw, exclude_kw, order_bys)
        # 返回字典形式的列表
        object_info_dict_list = []
        for object_info in object_infos:
            object_info_dict = {}
            object_info_dict['task_id'] = object_info.task.id
            object_info_dict['classname'] = object_info.classname
            object_info_dict['typename'] = object_info.typename
            object_info_dict['ship_number'] = '' if hasattr(object_info_dict,
                                                            'ship_number') else object_info.ship_number
            object_info_dict['confidence'] = object_info.confidence
            object_info_dict['id'] = object_info.id
            object_info_dict['image_center'] = [object_info.image_center_x, object_info.image_center_y]
            object_info_dict['bbox'] = [object_info.bbox_p1_x, object_info.bbox_p1_y, object_info.bbox_p2_x,
                                        object_info.bbox_p2_y,
                                        object_info.bbox_p3_x, object_info.bbox_p3_y, object_info.bbox_p4_x,
                                        object_info.bbox_p4_y
                                        ]
            object_info_dict['geo_bbox'] = [object_info.geo_bbox_p1_x, object_info.geo_bbox_p1_y,
                                            object_info.geo_bbox_p2_x,
                                            object_info.geo_bbox_p2_y, object_info.geo_bbox_p3_x,
                                            object_info.geo_bbox_p3_y, object_info.geo_bbox_p4_x,
                                            object_info.geo_bbox_p4_y
                                            ]
            object_info_dict['geo_center'] = [object_info.geo_center_longitude, object_info.geo_center_latitude]
            object_info_dict['target_slice_path'] = object_info.target_slice_path
            object_info_dict['area_slice_path'] = object_info.area_slice_path
            object_info_dict['fix_target_slice_path'] = object_info.fix_target_slice_path
            object_info_dict['detected_time'] = object_info.detected_time
            object_info_dict_list.append(object_info_dict)
        return object_info_dict_list

    # 根据目标id获取关联目标
    def get_object_infos_by_id(self, object_id):
        result_list = []
        object_info_by_id = self.find_one(dict(id=object_id))
        image_info = object_info_by_id.image
        other_ship_numbers_in_image = []
        objects_in_same_image = image_info.object_infos.all()
        print(len(objects_in_same_image))

        # 先找出同一张图其他舷号目标
        for object_info in objects_in_same_image:
            if object_info.ship_number is not None and object_info.ship_number != object_info_by_id.ship_number:
                other_ship_numbers_in_image.append(object_info.ship_number)
        # 找出同类型下的目标
        all_object_with_ship_number = self.find_all(filter_kw=dict(typename=object_info_by_id.typename),
                                                    exclude_kw=dict(id=object_info_by_id.id))
        for object_info in all_object_with_ship_number:
            # 排除同一张图里的其他舷号和其他舷号为空的目标
            if object_info.ship_number not in other_ship_numbers_in_image and object_info.ship_number is not None:
                result_list.append(model_to_dict(object_info))
        return model_to_dict(object_info_by_id), result_list

    # 任务表接口，继承自BaseDao


class TaskDao(BaseDao):

    def __init__(self, save_bulk_size=1):
        super(TaskDao, self).__init__(Task, save_bulk_size)
        self.table_name = 'mltds_task'

    # 由于Task表与ImageInfo, SampleInfo, ObjectInfo多个表关联，重写软删除方法
    def delete_by_fake(self, task):
        if task is None:
            return False
        # 先删除Task
        super().delete_by_fake(task)
        # 与task通过外键关联的各个表中的数据
        object_infos = task.object_infos.all()
        sample_infos = task.sample_infos.all()
        image_infos = task.image_infos.all()
        object_info_dao = ObjectInfoDao()
        sample_info_dao = SampleInfoDao()
        image_info_dao = ImageInfoDao()
        object_info_dao.delete_by_fake_bulk(object_infos)
        sample_info_dao.delete_by_fake_bulk(sample_infos)
        image_info_dao.delete_by_fake_bulk(image_infos)
        return True

    # def find_page(self, filter_kw, page, num_per_pages, order_bys):
    #     return super().find_page(filter_kw, page, num_per_pages, order_bys, self.table_name)


    def find_page(self, filter_kw, page, num_per_pages, order_bys):

        filter_kw = exclude_empty_and_none(filter_kw)
        select_str = None
        new_filter_kw = {}
        # 由于可能会涉及到连表查询，所有前面得带表名
        for key in filter_kw.keys():
            if key == 'user_id':
                new_filter_kw['{}.{}'.format('mltds_user', 'id')] = filter_kw[key]
            else:
                new_filter_kw['{}.{}'.format(self.table_name, key)] = filter_kw[key]
        filter_kw = new_filter_kw
        # 删除是必带的
        if '{}.is_deleted'.format(self.table_name) not in filter_kw:
            filter_kw['{}.is_deleted'.format(self.table_name)] = 0

        if 'mltds_user.id' in filter_kw.keys():
            select_str = 'select mltds_task.* from mltds_task inner join mltds_user on mltds_task.task_user_id = mltds_user.id and mltds_user.is_deleted={} ' \
                .format(filter_kw['{}.is_deleted'.format(self.table_name)])


        return super().find_page(filter_kw, page, num_per_pages, order_bys, self.table_name, select_str)




# 全球XX目标信息接口
class GlobalObjectInfoDao(BaseDao):

    def __init__(self, save_bulk_size=1):
        super(GlobalObjectInfoDao, self).__init__(GlobalObjectInfo, save_bulk_size)
        self.table_name = 'mltds_globalobjectinfo'

    def find_page(self, filter_kw, page, num_per_pages, order_bys):
        return super().find_page(filter_kw, page, num_per_pages, order_bys, self.table_name)


# 历史活动信息接口
class HistoryActivityInfoDao(BaseDao):

    def __init__(self, save_bulk_size=1):
        super(HistoryActivityInfoDao, self).__init__(HistoryActivityInfo, save_bulk_size)
        self.table_name = 'mltds_historyactivityinfo'

    def find_page(self, filter_kw, page, num_per_pages, order_bys):
        return super().find_page(filter_kw, page, num_per_pages, order_bys, self.table_name)

    def get_predict_ship_number(self, input_infos):
        for obj in input_infos['object_infos']:
            lon = obj['geo_center'][0]
            lat = obj['geo_center'][1]
            det_time = obj['detected_time']
            print("z" * 50)
            print(det_time)
            his_lst = self.find_queryset(filter_kw=dict(
                classname=obj['classname'],
                typename=obj['typename']
            ))
            # print(obj['classname'], obj['typename'])
            # print(his_lst)
            new_his_lst = []
            for his in his_lst:
                lonh = his.longitude
                lath = his.latitude
                dis = calculate_dist(lon, lat, lonh, lath)
                # print('distance:', dis)

                hours = delta_hours(det_time, his.show_up_time)
                # print('max distance:', hours * his.speed * 1.852)
                if hours * his.speed * 1.852 >= dis:  # 注意海里转换为公里
                    new_his_lst.append(his)
            if len(new_his_lst) != 0:
                new_his_lst.sort(key=lambda x: delta_hours(det_time, x.show_up_time))
                obj['ship_number'] = new_his_lst[0].ship_number
        return input_infos

    def save_his_act_info(self, json_path):
        save_dic = json.load(json_path)
        his_act_infos = save_dic['his_act_info']
        for his_act_info in his_act_infos:
            his_act_info_obj = self.create(his_act_info)
            self.save(his_act_info)


# 判断是否存在必填字段缺失
def nec_field_loss(input_dict: dict, fds: dict):
    output_dict = input_dict
    for key in fds:
        if key != 'id' and not fds[key] and key not in output_dict:
            print(key)
            return True
    return False


# 排除不需要的键
def exclude_dict_keys(input_dict: dict, fds: dict):
    output_dict = input_dict
    exclude_keys = [x for x in output_dict if x not in fds]
    for key in exclude_keys:
        output_dict.pop(key)
    return output_dict


# 排除字典中为空值的键
def exclude_empty_keys(input_dict):
    output_dict = input_dict
    delete_keys = []
    for key, value in output_dict.items():
        if key != 'task' and key != 'image':
            if value == None or value == '':
                delete_keys.append(key)
    for key in delete_keys:
        output_dict.pop(key)
    return output_dict


# 将空字符串变为None，禁止出现空字符串
def empty_string_to_none(input_dict):
    output_dict = input_dict
    delete_keys = []
    for key, value in output_dict.items():
        if value == '':
            output_dict[key] = None
    return output_dict


def exclude_empty_and_none(input_dict):
    delete_keys = []
    for key in input_dict.keys():
        if input_dict[key] is None or input_dict[key] == '':
            delete_keys.append(key)
    for d_key in delete_keys:
        input_dict.pop(d_key)
    return input_dict