# 格声 · 公共键盘自习室按键降噪围板摆位

柏津共享自习室的志愿排班组维护四排键盘桌。过去把围板效用只记一个响度值，容易忽略后排局部变响。顾及实际键区宽度时又可能挡住桌尾风口，围板试摆失败后出现库存占用未复位。格声把九点合成声学盘点、围板角度、风口和可接受的独立复测串到同一桌号。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
curl -fsS http://127.0.0.1:18473/health
docker compose exec -T backend python -m scripts.seed_demo
```

网关 18473，API 19473，数据库 17973，均绑定本机。接口说明用 `/openapi.json`。向 `POST /auth/login` 提交用户名和密码，后续请求使用 JWT。

| 账户 | 演示密码 | 角色 |
|---|---|---|
| admin | admin-hexin-demo | 建桌、独立实测确认 |
| operator | operator-hexin-demo | 九点采样、计算角度、预约围板 |
| viewer | viewer-hexin-demo | 查工位、模型和围板库存 |

## 09:15 东墙七号桌

1. 查 `/desks/R-E07`，键区宽 310 mm，桌后余量 130 mm。
2. 用 `POST /desks/R-E07/noise-surveys` 登记九点，后排模拟为 61、63、62 dBA。
3. 用 `POST /surveys/{id}/rank-screens` 排出三个角度。读取任务和 `/screen-options`。
4. 深围板 FELT-M 即使直放也会侵入规定的后部余量，不能预约。
5. 低围板的第一次实际后排复测不达下降要求，退回货架。改用 FELT-H 的 30° 角位。
6. 主管用 `POST /installations/{id}/verify` 填同位置三排复测。后排功率均值下降至少 3 dB 且任一点上升不超过 1 dB 时签位。

标准化后以 RBF 核岭回归估计后排衰减。种子有 36 条对照试装，特征为键区宽、围板高和角度。现场验收按后排三个点的能量平均进行。展示采用合成测量。状态与角度定义在 `backend/migrations` 和 `backend/domain`。五服务为 Nginx、FastAPI、worker、PostgreSQL 与 Redis。可仅启 db 和 redis 后安装 requirements，在 backend 中运行 `uvicorn main:app` 与 `python -m core.queue_worker`。端口、JWT、是否 seed 见 `.env.example`。MIT License。

## 实测回流与排板依据

每次独立实测确认（签位或退回）都会写入 `fit_evidence`，沿用预约时记下的桌宽和围板高度，不随后续更换的围板或目录改动漂移。迟到的复测和退回的复测同样入账，因此同尺寸的宽键桌下一次排板即可看到其他桌的实测衰减，而不是只靠 36 条种子试装外推。已签位的桌保留签位当时那块围板和那个角度。

- `POST /evidence/backfill`：以批号补录历史实测，单次事务。中断后以同一批号和同一批条目重放即可续完；重复条目不再入账，同键不同值会被拒绝。批号归首个提交人所有。补录结束后未决桌在**同一个快照**上重算，不会混用补录前后两版依据。
- `POST /surveys/rank-screens`（批量）：一次请求最多 100 张桌，共用同一证据快照和同一个模型；worker 也把队列里的排板任务合成一批处理，二十张桌同时排板的候选列表在百毫秒级出现。
- 每张 `sound_surveys` 记录 `evidence_watermark`，即可查看该桌候选所依据的最新证据编号；`GET /evidence` 与 `GET /evidence/batches/{code}` 可核对流水和批号进度。
