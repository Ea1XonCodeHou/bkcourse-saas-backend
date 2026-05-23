# -*- coding: utf-8 -*-

import logging

from django.db.models import F
from django.utils.deprecation import MiddlewareMixin

from home_application.models import ApiRequestCount

logger = logging.getLogger(__name__)

CMDB_BEHAVIORS = [
    "biz-list",
    "set-list",
    "module-list",
    "host-list",
    "host-detail",
]

JOB_BEHAVIORS = [
    "search-file",
    "backup-file",
    "backup-record",
]


class RecordUserBehaviorMiddleware(MiddlewareMixin):
    """
    自定义中间件：记录接口调用行为，用于后续 BKVision 统计分析。
    """

    def process_request(self, request):
        try:
            api_name = request.path.strip("/").split("/")[-1]
            if not api_name:
                return None

            api_category = (
                "CMDB"
                if api_name in CMDB_BEHAVIORS
                else "JOB"
                if api_name in JOB_BEHAVIORS
                else "Unknown"
            )

            api_request_count, _ = ApiRequestCount.objects.get_or_create(
                api_category=api_category,
                api_name=api_name,
            )
            api_request_count.request_count = F("request_count") + 1
            api_request_count.save(update_fields=["request_count"])
        except Exception as err:  # pylint: disable=broad-except
            logger.exception("Unexpected exception when recording user behavior: %s", err)

        return None
