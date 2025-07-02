import json
import os

from utils.db_utils import add_task, get_next_task_by_status, update_task_status, fail_task


class TaskQueue:

    def add_task(self, category, asins, complete_task_link, country):
        add_task(category, asins, complete_task_link, country)

    def get_next_task_by_status(self, status, next_status):
        return get_next_task_by_status(status, next_status)

    def complete_task(self, task_id, status):
        update_task_status(task_id, status)

    def fail_task(self, task_id):
        fail_task(task_id)
