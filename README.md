# 婚庆策划执行平台

策划师、新人、供应商三方协作完成婚礼方案的提案设计、预算审核、流程编排和现场执行调度，确保每个环节按时落地。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 婚礼方案 | `proposal` | 方案书 | 婚礼主题、场地类型、宾客规模 |
| 场地面审 | `venue` | 场地记录 | 场地名称、可用档期、容纳人数 |
| 供应商报价 | `vendor_quote` | 报价单 | 供应商名称、服务品类、单价明细 |
| 流程彩排 | `runway` | 彩排记录 | 彩排日期、参与人员、环节时长 |
| 费用管控 | `cost_control` | 支出记录 | 费用项目、预算额度、实际支出 |
| 宾客名册 | `guest_list` | 宾客信息 | 宾客姓名、关系分类、席位安排 |
| 仪式流程 | `ceremony_flow` | 流程环节 | 环节名称、预定时间、负责人选 |
| 餐饮桌次 | `catering` | 宴席方案 | 菜单套餐、桌数安排、忌口清单 |
| 布置工程 | `decoration` | 布置方案 | 设计效果、材料清单、搭建日期 |
| 礼服试穿 | `dress_fitting` | 试穿记录/回执 | 礼服款式、尺码修改、返修状态、取件确认 |
| 妆发造型 | `makeup` | 妆发接妆凭单 | 化妆师、接妆步骤、化妆师到店、档位状态 |
| 摄影录像 | `photo_video` | 拍摄计划 | 摄影师、拍摄清单、取景地点 |
| 演出节目 | `entertainment` | 节目单 | 节目类型、表演时长、演员名单 |
| 婚车调度 | `transport` | 车辆安排 | 车辆型号、司机安排、接送路线 |
| 应急预案 | `emergency` | 应急方案 | 风险场景、备选方案、联系人 |
| 排期统筹 | `rehearsal_schedule` | 时间节点 | 任务名称、开始时间、截止时间 |
| 合同管理 | `contract` | 服务合同 | 签约方、服务内容、合同金额 |
| 善后收尾 | `post_wedding` | 收尾记录 | 归还事项、结算金额、完成日期 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 接妆到位档位核验（妆发造型 × 礼服试穿）

礼服试穿用「妆发接妆凭单」关联衣件和当班化妆师，凭单用实际可到位时间核对每个步骤的
开工条件与人员占用，前端工作台在导航「接妆档位核验」（`/slot-workbench`）。

档位规则（见 `app/services/makeup.py`、`app/services/dress_fitting.py`）：

- **签收冻结**：签收接妆凭单时关联礼服试穿单，冻结每个步骤的名称、耗时与化妆师；
  换档只能改仍「未开始」的步骤，已开始/已完工的原始内容（`签收快照`）保留。
- **礼服卡口**：`需要礼服=true` 的步骤不能早于礼服取件确认；返修通知只登记预计可取件
  时刻，不替代取件确认，取件前这些步骤不排档位。
- **独立发型逐项标明**：`独立完成=true` 的发型部分不占当班化妆师档位，核验报告逐项列出。
- **化妆师占用上限**：只有 `本人完成=true` 的步骤计入化妆师占用；同一化妆师在重叠时段
  （半开区间，首尾相接不算冲突）不得接两个必须本人完成的工作，外部预约同样计入。
- **晚到交接**：取件人员凭单放行礼服后，关联凭单的后半程步骤解锁，可继续办理。

专用接口（均返回 `{ ok, message, entry }`，核验接口的 `entry` 含 `report`）：

| 接口 | 作用 |
| --- | --- |
| `POST /api/makeup/vouchers/sign` | 签收接妆凭单，关联礼服试穿单并冻结步骤 |
| `POST /api/makeup/vouchers/{id}/verify` | 按实际可到位时间核验档位（不落库） |
| `POST /api/makeup/vouchers/{id}/confirm-slots` | 确认可到位档位并写回未开始步骤 |
| `POST /api/makeup/vouchers/{id}/steps/start` / `complete` | 步骤开工 / 完工 |
| `POST /api/makeup/vouchers/{id}/steps/reschedule` | 未开始步骤换档 |
| `POST /api/makeup/artists/bookings` | 登记化妆师外部预约占用 |
| `POST /api/dress_fitting/{id}/repair` | 裁缝返修通知（更新可取件时刻） |
| `POST /api/dress_fitting/{id}/pickup` | 凭接妆凭单取件确认、放行礼服 |

端到端场景测试在 `backend/tests/e2e_slot.py`（起服务后用 `python -I tests/e2e_slot.py` 运行）。
