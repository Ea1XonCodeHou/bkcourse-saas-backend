# -*- coding: utf-8 -*-
"""
Tencent is pleased to support the open source community by making 蓝鲸智云PaaS平台社区版 (BlueKing PaaS Community
Edition) available.
Copyright (C) 2017-2021 THL A29 Limited, a Tencent company. All rights reserved.
Licensed under the MIT License (the "License"); you may not use this file except in compliance with the License.
You may obtain a copy of the License at
http://opensource.org/licenses/MIT
Unless required by applicable law or agreed to in writing, software distributed under the License is distributed on
an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the License for the
specific language governing permissions and limitations under the License.
"""
import json
import time

from django.http import JsonResponse
from django.shortcuts import render

from blueking.component.shortcuts import get_client_by_request
from home_application.constants import MAX_ATTEMPTS, JOB_RESULT_ATTEMPTS_INTERVAL, JOB_BK_BIZ_ID, BK_JOB_HOST, \
    WEB_SUCCESS_CODE, SEARCH_FILE_PLAN_ID, WAITING_CODE, SUCCESS_CODE, BACKUP_FILE_PLAN_ID
from home_application.models import BackupRecord, BizInfo


# 开发框架中通过中间件默认是需要登录态的，如有不需要登录的，可添加装饰器login_exempt
# 装饰器引入 from blueapps.account.decorators import login_exempt
def home(request):
    """
    首页
    """
    return render(request, "home_application/index_home.html")


def dev_guide(request):
    """
    开发指引
    """
    return render(request, "home_application/dev_guide.html")


def contact(request):
    """
    联系页
    """
    return render(request, "home_application/contact.html")


def get_bizs_list(request):
    """
    获取业务列表
    """
    # 优先从数据库获取业务列表
    bizs = BizInfo.objects.all()
    if bizs.exists():
        return JsonResponse({
            "result": True,
            "data": {
                "count": bizs.count(),
                "info": list(bizs.values("bk_biz_id", "bk_biz_name"))
            },
        })
    # 数据库没有数据->调用接口并保存
    client = get_client_by_request(request)
    kwargs = {
        "fields": [
            "bk_biz_id",
            "bk_biz_name"
        ],
        "page": {
            "start": 0,
            "limit": 10,
            "sort": ""
        }
    }
    result = client.cc.search_business(kwargs)
    if result.get("result") and "data" in result:
        biz_list = result["data"]["info"]
        for biz in biz_list:
            BizInfo.objects.update_or_create(  # 这段是检测业务id是否存在，存在则更新，不存在则创建
                bk_biz_id=biz["bk_biz_id"],
                defaults={"bk_biz_name": biz["bk_biz_name"]}
            )
        return JsonResponse(result)

    return JsonResponse(result)


# 请仿照此前的接口，实现查询集群列表接口
def get_sets_list(request):
    """
    根据业务ID，查询业务下的集群列表
    """
    client = get_client_by_request(request)
    # 请求参数
    kwargs = {
        "bk_biz_id": request.GET.get('bk_biz_id'),  # 从request.GET中获取传递的查询参数
        "fields": ["bk_set_id", "bk_set_name", "bk_biz_id", "bk_created_at", "bk_supplier_account"],
    }
    result = client.cc.search_set(kwargs)
    return JsonResponse(result)


def get_modules_list(request):
    """
    根据业务ID和集群ID，查询对应下辖的模块列表
    """
    client = get_client_by_request(request)
    # 构造请求参数
    kwargs = {
        "bk_biz_id": request.GET.get('bk_biz_id'),
        "bk_set_id": request.GET.get("bk_set_id"),
        "fields": ["bk_module_id", "bk_module_name", "bk_set_id", "bk_biz_id", "bk_created_at", "bk_supplier_account"],
    }
    result = client.cc.search_module(kwargs)
    return JsonResponse(result)


def get_hosts_list(request):
    """
    根据传递的查询条件，包括但不限于（业务ID、集群ID、模块ID、主机ID、主机维护人）
    查询主机列表
    """
    client = get_client_by_request(request)
    # 构造请求参数
    kwargs = {
        "bk_biz_id": request.GET.get("bk_biz_id"),
        # TODO 待优化项：学有余力的同学可尝试实现分页
        "page": {
            "start": 0,
            "limit": 100,
        },
        "fields": [
            "bk_host_id",  # 主机ID
            "bk_cloud_id",  # 云区域ID
            "bk_host_innerip",  # 主机内网IP
            "bk_os_type",  # 操作系统类型
            "bk_mac",  # 主机MAC地址
            "operator",  # 操作人
            "bk_bak_operator"  # 备份维护人
        ]
    }

    # 添加可选参数，包括但不限于主机ID、集群ID、模块ID...
    if request.GET.get("bk_set_id"):
        # kwargs["bk_set_id"] = request.GET.get("bk_set_id")    // 错误写法，注意数据结构数据结构与接口文档保持一致
        kwargs["bk_set_ids"] = [int(request.GET.get("bk_set_id"))]  # 注意接口文档，request.GET.get()返回的是字符串

    if request.GET.get("bk_module_id"):
        kwargs["bk_module_ids"] = [int(request.GET.get("bk_module_id"))]  # 注意这里的数据结构，仔细阅读接口文档

    rules = []  # 额外查询参数，配置查询规则
    if request.GET.get("operator"):
        rules.append({
            "field": "operator",
            "operator": "equal",
            "value": request.GET.get("operator")
        })

    # TODO：添加额外查询参数

    if rules:
        kwargs["host_property_filter"] = {
            "condition": "AND",
            "rules": rules
        }

    result = client.cc.list_biz_hosts(kwargs)
    return JsonResponse(result)


def get_host_detail(request):
    """
    根据主机ID，查询主机详情信息
    """
    client = get_client_by_request(request)

    kwargs = {
        "bk_host_id": request.GET.get("bk_host_id")
    }

    result = client.cc.get_host_base_info(kwargs)
    return JsonResponse(result)


def search_file(request):
    """
    根据主机IP、文件目录和文件后缀，查询符合条件的主机文件
    """
    host_id_list_str = request.GET.get("host_id_list", "")
    search_path = request.GET.get("search_path", "")
    suffix = request.GET.get("suffix", "")

    if not host_id_list_str or not search_path or not suffix:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "参数缺失，请检查 host_id_list、search_path、suffix",
                "data": [],
            }
        )

    try:
        host_id_list = [int(bk_host_id) for bk_host_id in host_id_list_str.split(",") if bk_host_id.strip()]
    except ValueError:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "host_id_list 参数格式错误，应为逗号分隔的数字列表",
                "data": [],
            }
        )

    kwargs = {
        "bk_scope_type": "biz",
        "bk_scope_id": JOB_BK_BIZ_ID,
        "job_plan_id": SEARCH_FILE_PLAN_ID,
        "global_var_list": [
            {
                "name": "host_list",
                "server": {
                    "host_id_list": host_id_list,
                },
            },
            {
                "name": "search_path",
                "value": search_path,
            },
            {
                "name": "suffix",
                "value": suffix,
            },
        ],
    }

    client = get_client_by_request(request)
    execute_result = client.jobv3.execute_job_plan(**kwargs)
    if not execute_result.get("result"):
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": execute_result.get("message", "执行文件查询方案失败"),
                "data": [],
            }
        )

    job_instance_id = execute_result.get("data", {}).get("job_instance_id")
    if not job_instance_id:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "未获取到 job_instance_id",
                "data": [],
            }
        )

    status_kwargs = {
        "bk_scope_type": "biz",
        "bk_scope_id": JOB_BK_BIZ_ID,
        "job_instance_id": job_instance_id,
    }

    attempts = 0
    step_instance_list = []
    while attempts < MAX_ATTEMPTS:
        status_result = client.jobv3.get_job_instance_status(**status_kwargs)
        if not status_result.get("result"):
            return JsonResponse(
                {
                    "result": False,
                    "code": 1,
                    "message": status_result.get("message", "查询作业执行状态失败"),
                    "data": [],
                }
            )

        step_instance_list = status_result.get("data", {}).get("step_instance_list", [])
        if not step_instance_list:
            time.sleep(JOB_RESULT_ATTEMPTS_INTERVAL)
            attempts += 1
            continue

        status = step_instance_list[0].get("status")
        if status == WAITING_CODE:
            time.sleep(JOB_RESULT_ATTEMPTS_INTERVAL)
        elif status != SUCCESS_CODE:
            return JsonResponse(
                {
                    "result": False,
                    "code": 0,
                    "message": "search failed",
                    "job_url": "{}/{}/execute/task_instance/{}".format(BK_JOB_HOST, JOB_BK_BIZ_ID, job_instance_id),
                    "data": [],
                }
            )
        else:
            break
        attempts += 1

    if attempts >= MAX_ATTEMPTS or not step_instance_list:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "查询作业结果超时",
                "job_url": "{}/{}/execute/task_instance/{}".format(BK_JOB_HOST, JOB_BK_BIZ_ID, job_instance_id),
                "data": [],
            }
        )

    step_instance_id = step_instance_list[0].get("step_instance_id")
    if not step_instance_id:
        step_instance_id = step_instance_list[0].get("id")
    if not step_instance_id:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "未获取到 step_instance_id",
                "data": [],
            }
        )

    log_list = []
    for bk_host_id in host_id_list:
        log_kwargs = {
            "bk_scope_type": "biz",
            "bk_scope_id": JOB_BK_BIZ_ID,
            "job_instance_id": job_instance_id,
            "step_instance_id": step_instance_id,
            "bk_host_id": bk_host_id,
        }
        log_result = client.jobv3.get_job_instance_ip_log(**log_kwargs)
        if not log_result.get("result"):
            log_list.append(
                {
                    "bk_host_id": bk_host_id,
                    "message": log_result.get("message", "查询作业日志失败"),
                }
            )
            continue

        response = log_result.get("data", {})
        step_res = response.get("log_content", "")

        if not step_res:
            log_list.append(
                {
                    "bk_host_id": bk_host_id,
                    "message": "未获取到日志内容",
                }
            )
            continue

        try:
            json_step_res = json.loads(step_res)
        except (TypeError, json.JSONDecodeError):
            json_step_res = {
                "message": "作业日志非JSON格式，请到JOB平台查看详情",
            }

        json_step_res["bk_host_id"] = response.get("bk_host_id", bk_host_id)
        log_list.append(json_step_res)

    res_data = {
        "result": True,
        "code": WEB_SUCCESS_CODE,
        "job_instance_id": job_instance_id,
        "job_url": "{}/{}/execute/task_instance/{}".format(BK_JOB_HOST, JOB_BK_BIZ_ID, job_instance_id),
        "data": log_list,
    }
    return JsonResponse(res_data)


def backup_file(request):
    """
    根据主机IP、文件目录和文件后缀，备份符合条件的主机文件到指定目录
    """
    host_id_list_str = request.GET.get("host_id_list", "")
    search_path = request.GET.get("search_path", "")
    suffix = request.GET.get("suffix", "")
    backup_path = request.GET.get("backup_path", "")

    if not host_id_list_str or not search_path or not suffix or not backup_path:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "参数缺失，请检查 host_id_list、search_path、suffix、backup_path",
                "data": [],
            }
        )

    try:
        host_id_list = [int(bk_host_id) for bk_host_id in host_id_list_str.split(",") if bk_host_id.strip()]
    except ValueError:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "host_id_list 参数格式错误，应为逗号分隔的数字列表",
                "data": [],
            }
        )

    kwargs = {
        "bk_scope_type": "biz",
        "bk_scope_id": JOB_BK_BIZ_ID,
        "job_plan_id": BACKUP_FILE_PLAN_ID,
        "global_var_list": [
            {
                "name": "host_list",
                "server": {
                    "host_id_list": host_id_list,
                },
            },
            {
                "name": "search_path",
                "value": search_path,
            },
            {
                "name": "suffix",
                "value": suffix,
            },
            {
                "name": "backup_path",
                "value": backup_path,
            },
        ],
    }

    client = get_client_by_request(request)
    execute_result = client.jobv3.execute_job_plan(**kwargs)
    if not execute_result.get("result"):
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": execute_result.get("message", "执行文件备份方案失败"),
                "data": [],
            }
        )

    job_instance_id = execute_result.get("data", {}).get("job_instance_id")
    if not job_instance_id:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "未获取到 job_instance_id",
                "data": [],
            }
        )

    status_kwargs = {
        "bk_scope_type": "biz",
        "bk_scope_id": JOB_BK_BIZ_ID,
        "job_instance_id": job_instance_id,
    }

    attempts = 0
    step_instance_list = []
    while attempts < MAX_ATTEMPTS:
        status_result = client.jobv3.get_job_instance_status(**status_kwargs)
        if not status_result.get("result"):
            return JsonResponse(
                {
                    "result": False,
                    "code": 1,
                    "message": status_result.get("message", "查询作业执行状态失败"),
                    "data": [],
                }
            )

        step_instance_list = status_result.get("data", {}).get("step_instance_list", [])
        if not step_instance_list:
            time.sleep(JOB_RESULT_ATTEMPTS_INTERVAL)
            attempts += 1
            continue

        status = step_instance_list[0].get("status")
        if status == WAITING_CODE:
            time.sleep(JOB_RESULT_ATTEMPTS_INTERVAL)
        elif status != SUCCESS_CODE:
            return JsonResponse(
                {
                    "result": False,
                    "code": 0,
                    "message": "backup failed",
                    "job_url": "{}/{}/execute/task_instance/{}".format(BK_JOB_HOST, JOB_BK_BIZ_ID, job_instance_id),
                    "data": [],
                }
            )
        else:
            break
        attempts += 1

    if attempts >= MAX_ATTEMPTS or not step_instance_list:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "查询作业结果超时",
                "job_url": "{}/{}/execute/task_instance/{}".format(BK_JOB_HOST, JOB_BK_BIZ_ID, job_instance_id),
                "data": [],
            }
        )

    step_instance_id = step_instance_list[0].get("step_instance_id")
    if not step_instance_id:
        step_instance_id = step_instance_list[0].get("id")
    if not step_instance_id:
        return JsonResponse(
            {
                "result": False,
                "code": 1,
                "message": "未获取到 step_instance_id",
                "data": [],
            }
        )

    operator = getattr(getattr(request, "user", None), "username", "") or ""
    job_link = "{}/biz/{}/execute/task/{}".format(BK_JOB_HOST, JOB_BK_BIZ_ID, job_instance_id)

    log_list = []
    for bk_host_id in host_id_list:
        log_kwargs = {
            "bk_scope_type": "biz",
            "bk_scope_id": JOB_BK_BIZ_ID,
            "job_instance_id": job_instance_id,
            "step_instance_id": step_instance_id,
            "bk_host_id": bk_host_id,
        }
        log_result = client.jobv3.get_job_instance_ip_log(**log_kwargs)
        if not log_result.get("result"):
            log_list.append(
                {
                    "bk_host_id": bk_host_id,
                    "message": log_result.get("message", "查询作业日志失败"),
                }
            )
            continue

        response = log_result.get("data", {})
        step_res = response.get("log_content", "")
        if not step_res:
            log_list.append(
                {
                    "bk_host_id": bk_host_id,
                    "message": "未获取到日志内容",
                }
            )
            continue

        try:
            json_step_res = json.loads(step_res)
        except (TypeError, json.JSONDecodeError):
            log_list.append(
                {
                    "bk_host_id": bk_host_id,
                    "message": "作业日志非JSON格式，请到JOB平台查看详情",
                }
            )
            continue

        final_host_id = response.get("bk_host_id", bk_host_id)
        if isinstance(json_step_res, list):
            for one_record in json_step_res:
                if not isinstance(one_record, dict):
                    continue
                one_record["bk_host_id"] = final_host_id
                one_record["bk_file_dir"] = search_path
                one_record["bk_file_suffix"] = suffix
                one_record["bk_file_operator"] = operator
                one_record["bk_job_link"] = job_link
                log_list.append(one_record)
                BackupRecord.objects.create(**one_record)
        elif isinstance(json_step_res, dict):
            json_step_res["bk_host_id"] = final_host_id
            json_step_res["bk_file_dir"] = search_path
            json_step_res["bk_file_suffix"] = suffix
            json_step_res["bk_file_operator"] = operator
            json_step_res["bk_job_link"] = job_link

            if json_step_res.get("message"):
                log_list.append(json_step_res)
            else:
                if "bk_backup_name" not in json_step_res:
                    json_step_res["bk_backup_name"] = json_step_res.get("backup_name", "")
                if "bk_file_create_time" not in json_step_res:
                    json_step_res["bk_file_create_time"] = json_step_res.get("create_time", "")
                log_list.append(json_step_res)
                BackupRecord.objects.create(**json_step_res)
        else:
            log_list.append(
                {
                    "bk_host_id": final_host_id,
                    "message": "作业日志结构异常",
                }
            )

    return JsonResponse(
        {
            "result": True,
            "code": WEB_SUCCESS_CODE,
            "job_instance_id": job_instance_id,
            "job_url": job_link,
            "data": log_list,
        }
    )


def get_backup_record(request):
    """
    查询备份记录
    """
    res_data = {
        "result": True,
        "data": list(BackupRecord.objects.all().order_by("-id").values()),
        "code": WEB_SUCCESS_CODE,
    }
    return JsonResponse(res_data)
