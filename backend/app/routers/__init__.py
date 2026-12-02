"""业务路由汇总：接妆档位专用路由先注册，通用资源路由兜底动态模块路径。"""
from __future__ import annotations

from app.routers import resource, slot

ROUTERS = [slot, resource]
