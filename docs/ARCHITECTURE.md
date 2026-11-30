# Thiết kế hệ thống aiops

Tài liệu này mô tả hệ thống **như đang chạy**: thành phần, luồng chính, dữ liệu và các bất biến không được phá.
Chi tiết từng phần nằm ở tài liệu riêng (mục cuối). Lý do của từng quyết định và điểm khác thiết kế gốc nằm ở `docs/PLAN.md`;
thiết kế gốc là `Kiến trúc tích lũy tri thức tự động cho AI Agent.md`.

Tài liệu phải đúng với mã ở mọi commit. Quy tắc cập nhật ở `CLAUDE.md`, mục "Cập nhật tài liệu".

## 1. Tổng quan

aiops là agent vận hành hạ tầng cho nhiều team (tenant). Agent:

- trả lời và làm việc trong chat bằng công cụ thật (Kubernetes, Helm, OpenStack, Prometheus, Alertmanager, Grafana,
  Elasticsearch, GitLab, SQL, Web/HTTP);
- tự nhận cảnh báo, gom thành sự cố, điều tra chỉ đọc, đề xuất lệnh khắc phục;
- tự tích lũy tri thức từ lượt chat, tài liệu tải lên và sự cố đã xử lý xong, rồi dùng lại ở lượt sau.

Mọi lệnh gọi công cụ, của người hay của luồng nền, đi qua **một** cổng: `gateway.invoke`.

```mermaid
flowchart LR
  UI[Giao diện web<br/>static/*.js] -->|HTTP + SSE| API[api.py]
  API --> Agent[agent.py<br/>vòng lặp LLM]
  API --> Jobs[jobs.py<br/>việc chạy lâu]
  API --> Acc[accounts.py<br/>tenant, tài khoản]
  Agent --> Conv[conversation.py<br/>lịch sử + tri thức]
  Conv --> Ret[retrieval.py<br/>L3]
  Agent --> GW[gateway.py<br/>4 cửa quyết định]
  GW --> AM[automode.py<br/>classifier]
  GW --> Undo[undo.py]
  GW --> Conn[connectors/*<br/>qua net.py, proxy.py]
  Conn --> Ext[(Hệ thống thật)]
  Sched[scheduler.py<br/>2 luồng nền] --> Learn[learning.py<br/>Reflector→Curator]
  Sched --> Inc[incidents/*]
  Sched --> Topo[topology.py]
  Learn --> KU[knowledge.py<br/>L1]
  KU --> Comp[compiler.py<br/>L2 git]
  Inc --> Agent
  Agent --> LLM[llm.py<br/>Anthropic / OpenAI / heuristic]
  API & Agent & GW & Learn & Inc --> DB[(SQLite WAL<br/>db.py)]
```

## 2. Mô hình chạy

| Khía cạnh | Thiết kế | Hệ quả |
|---|---|---|
| Tiến trình | Một tiến trình uvicorn, `--workers 1` | Lịch nền, khóa Compiler, bảng lượt đang chạy (`live.py`) và trạng thái trong bộ nhớ của sự cố đều nằm trong tiến trình. Không chạy nhiều worker. |
| Lưu trữ | SQLite WAL + FTS5 ở `AIOPS_DATA_DIR` (`/data` trong container); tri thức L2 là repo git riêng mỗi tenant trong `knowledge/` | Sao lưu bằng `sqlite3.backup()`, không `cp` file. |
| Luồng nền | `scheduler.py` có 2 luồng: vòng chính mỗi `AIOPS_SCHEDULER_INTERVAL` (60 s) và vòng cảnh báo mỗi 15 s | Vòng học gọi LLM lâu không làm trễ việc lấy cảnh báo. |
| Việc chạy lâu từ UI | `jobs.py`: luồng nền, trạng thái ở bảng `job`; request chờ tối đa vài giây rồi trả job để trang theo dõi | F5 hay người khác mở cùng trang vẫn thấy việc đang chạy. Mỗi (tenant, kind, target) chạy một lượt một lúc. `jobs.recover` đánh dấu việc dở dang khi khởi động lại. |
| Lượt chat | Chạy ở luồng riêng, sự kiện đẩy qua SSE; `live.py` giữ sự kiện của lượt đang chạy | Tải lại trang thì xem tiếp được; nút dừng đặt `StopFlag`. |
| Khởi động (`api.lifespan`) | `seed` → chuẩn hóa tên thực thể → tiếp tục tách tài liệu dở → `jobs.recover` → tiếp tục tổng hợp KU → bật scheduler | |

### Vòng nền

- **Vòng chính** (`scheduler.tick`): hết hạn phê duyệt, dọn kết quả công cụ cũ; với từng tenant chưa lưu trữ: kiểm tra kho mỗi ngày
  (`lint`, rồi `dedup` ở luồng riêng), tách tài liệu nguồn, học khi đủ episode hoặc có thất bại rồi biên dịch L2.
- **Vòng cảnh báo** (`scheduler.alert_tick`): lấy cảnh báo và xử lý sự cố (`incidents.tick`), kiểm tra sau khi chạy lệnh ghi
  (`undo.tick`), quét topology khi cần (`topology.tick`, luồng riêng).

## 3. Đa tenant và quyền

- **Cấp bậc:** `org` → `tenant` (team) → `membership(tenant, user, role)`. Vai trò: `viewer` (chỉ xem), `member`, `tenant_admin`, `approver:<env>`.
  `app_user.is_org_admin` là quản trị toàn tổ chức (LLM, proxy, cho phép mạng nội bộ, quota, tenant, tài khoản).
- **Quản lý** (`accounts.py`): org admin tạo, đổi tên, lưu trữ, khôi phục tenant và tạo, sửa, đặt lại mật khẩu, vô hiệu hóa tài khoản
  (`/api/admin/*`). Tenant admin thêm tài khoản có sẵn vào tenant của mình, đặt vai trò, gỡ thành viên (`/api/tenant/members`), nhưng không tự
  bỏ quyền tenant admin hay tự rời tenant. Không xóa hẳn: tenant lưu trữ (`tenant.archived_at`) bị ẩn khỏi mọi người kể cả org admin và vòng
  nền bỏ qua, dữ liệu giữ nguyên; tài khoản vô hiệu hóa (`app_user.disabled_at`) không đăng nhập được, mất mọi phiên và mọi membership,
  tên vẫn hiện trong audit. Mật khẩu do máy chủ sinh chỉ trả về một lần.
- **Cô lập:** mọi truy vấn lọc `tenant_id` ở tầng truy vấn (SQLite không có RLS). API kiểm tra thành viên trước khi đọc.
- **Overlay chính sách của tenant chỉ siết**, không nới: tự chạy → auto mode → hỏi → chặn.
- **Tài khoản bot** `aiops-alerts` của từng tenant chạy lệnh của luồng sự cố, vai trò `member`; mọi luật vẫn áp dụng.

## 4. Luồng một lượt chat

`api` (POST chat, SSE) → `agent.run_task`:

1. **Quota:** hết token quy đổi trong ngày thì dừng (`QuotaExceeded`), lượt chờ "Tiếp tục".
2. **Router** (model nhanh) xếp loại việc và thực thể.
3. **Lắp ngữ cảnh** (`conversation.py`):
   - system prompt cố định theo tenant (giữ prompt cache);
   - lịch sử phát lại nguyên văn, chỉ nối thêm, ngân sách `budget_history` 24k;
   - khối `<context>` của lượt: core, playbook, KU tìm được, sự cố liên quan; phần đã có trong lịch sử được bỏ.
     Kèm một dòng màn người dùng đang mở cạnh chat (`ChatBody.page`, `api._viewing`). Với sự cố, tiêu đề đọc từ DB, không lấy nhãn của client.
4. **Vòng lặp model ↔ công cụ:** mỗi lệnh gọi qua `gateway.invoke`. Đọc chạy song song (tối đa `max_parallel_tools` = 8, overlay chỉ hạ; 4 lệnh cùng lúc mỗi kết nối), ghi chạy tuần tự.
   Agent có thêm `search_knowledge`, `read_knowledge_page`, `read_skill`, giao việc cho agent con chỉ đọc (`delegate`) và chạy nền.
   Kết quả lớn lưu ở server (`results.py`), context chỉ nhận `result_id` và bản xem trước, lọc bằng `data.*`.
5. **Lệnh cần duyệt:** lượt kết thúc với thẻ duyệt. Khi mọi lệnh chờ của lượt đã được quyết định, agent tự chạy một lượt tiếp với kết quả.
6. **Ghi episode** (L0, chỉ ghi thêm) và `llm_call` (token từng lần gọi).

## 5. Gateway: quyết định một lệnh

Chi tiết và ma trận đầy đủ ở `docs/TOOLS.md`, mục "Gateway quyết định thế nào". Tóm tắt thứ tự, dừng ở bước đầu tiên khớp:

1. Công cụ chưa đăng ký → chặn. Luật `deny`, ô `block` → chặn.
2. Bắt buộc hỏi: change freeze, quota ghi, chạy thử lỗi, `auto_execute`, lý do của luồng sự cố.
3. Ma trận rủi ro R0–R4 × môi trường dev/staging/prod (prod R2+ luôn cần người).
4. Ô auto mode: classifier (`automode.py`) xét theo **ý người dùng và các lệnh đã gọi**, không đọc kết quả công cụ hay lời agent.
5. Grant "cho phép trong 1 giờ".
6. Lệnh ghi tự chạy còn phải **hoàn tác được và đáng tin** (`undo.py`, module `connectors/*_undo.py`).

Mọi quyết định ghi `tool_call_audit`. Connector chỉ gọi mạng qua `net.py` (chống SSRF, ghim IP) và `proxy.py` (PAC).
Secret của kết nối mã hóa bằng khóa chủ `AIOPS_SECRET_KEY` để ngoài volume dữ liệu.

## 6. Tri thức: L0 → L3

| Lớp | Nội dung | Mã | Bảng |
|---|---|---|---|
| L0 | Episode: mỗi lượt, bất biến (trigger chặn sửa/xóa) | `agent.py` | `episode`, `conversation` |
| L1 | Knowledge unit (KU) nguyên tử, hai trục thời gian, mọi thay đổi ghi sự kiện để rollback | `knowledge.py`, `entities.py` | `knowledge_unit`, `ku_event`, `ku_edge`, `entity_alias` |
| L2 | Playbook, core, trang thực thể, Skill, dựng xác định từ KU active (LLM không viết playbook); repo git mỗi tenant, nhánh `proposal/*`, golden task chặn publish | `compiler.py` | `compile_run`, `golden_task`, `skill` |
| L3 | Truy xuất lai: lọc phạm vi/hiệu lực → vector băm + BM25 → mở rộng 1 bước theo `ku_edge` → xếp theo độ hữu ích | `retrieval.py` | `ku_fts` |

**Luồng học** (`learning.py`, chạy nền, agent không chờ): LLM-as-judge chấm episode chưa có kết quả → Reflector rút bài học →
Curator so với KU lân cận (thêm, sửa, bỏ) → cổng duyệt → Compiler.
Nguồn khác: tài liệu tải lên và sự cố đã xử lý (`sources.py`, `source_doc`), lệnh bị từ chối (`learn_from_denials`).
Người dùng tự thêm KU (form `kuForm`, `POST /api/ku`, hoặc từ câu trả lời trong chat): thành ứng viên, trừ ký ức cá nhân và khi admin chọn "chấp nhận luôn".
Trong lúc gõ, `knowledge.similar` (cosine trên vector băm) báo KU gần giống để tránh thêm bản trùng.
Bảo trì: `lint.py` (loại ứng viên quá hạn, gợi ý gộp thực thể), `dedup.py` (gộp KU trùng; nhóm có KU đang dùng chờ admin).
Việc chờ người quyết (ứng viên, mâu thuẫn tính lúc gọi, đề xuất gộp) gom ở `GET /api/knowledge/inbox`, cho badge và dải "Cần quyết định" của tab Tri thức;
`GET /api/ku` lọc theo chữ (`q`), sắp xếp và phân trang cho danh sách KU.
Công cụ học được: `learned.py`, mỗi bước vẫn qua gateway.

## 7. Sự cố

`incidents/*`, kế hoạch ở `docs/INCIDENTS-PLAN.md`, `docs/INCIDENTS-REFACTOR.md`.

```
ingest (Alertmanager/Prometheus, khử trùng theo fingerprint)
 → grouping (luật nhãn, quan hệ k8s, topology, rồi mới LLM)
 → investigate (agent chỉ đọc, luồng nền) → báo cáo + chuỗi 5 Whys + đề xuất lệnh
 → actions (lệnh qua gateway, độ tin thấp bị ép hỏi) → xác minh cảnh báo đã hết
 → summary, export (bản nháp issue/postmortem), notify (webhook), quality (chấm điều tra)
```

- Mức xử lý 1–3 (`rootcause.py`) và cách hiện (`present.py`) **tính lúc đọc**, không lưu: đổi luật không cần chạy lại dữ liệu.
- Dòng thời gian chỉ gồm lệnh đã chạy; dữ liệu ẩn lúc đọc, không xóa.
- Topology dùng cho điều tra, đồ thị trang sự cố, khoanh vùng và gom cảnh báo: xem mục 8.

## 8. Topology

Mã ở `aiops/topology.py`; lý do và các giai đoạn ở `docs/TOPOLOGY-PLAN.md`. Đã làm giai đoạn A, B1–B3 và E (tầng ứng dụng từ trace); B4 (màn Topology riêng), C, D chưa làm.

**Nguyên tắc:** topology đã lưu **không phải fact**. Mỗi cạnh có khoảng hiệu lực, mức tin tính theo từng cạnh tại thời điểm hỏi
(thường là lúc cảnh báo bắt đầu). Căn cứ của điều tra vẫn là bước đọc trực tiếp `S<n>` qua gateway; cạnh "gợi ý" kèm lệnh đọc lại.

```mermaid
flowchart LR
  subgraph Quét["Quét (luồng nền, tài khoản bot)"]
    OS[OpenStack<br/>servers, volumes] --> Store
    K8S[kubectl<br/>nodes, pv, pods, svc,<br/>endpointslices, httproute] --> Store
    PROM[Prometheus<br/>service graph của Tempo] --> Store
    TEMPO[API Tempo qua kubectl<br/>pod của service] --> Store
    Store[_store: đóng cạnh cũ,<br/>mở cạnh mới]
  end
  Store --> DB[(topo_entity<br/>topo_edge<br/>topo_scan)]
  DB --> N[neighbors<br/>công cụ data.topology]
  DB --> V[incident_view<br/>đồ thị trang sự cố]
  DB --> M[infra_match<br/>gom cảnh báo]
  DB --> C[changes<br/>data.recent_changes]
```

### Mô hình dữ liệu

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `topo_entity` | `id`, `type`, `name`, `attrs` (JSON), `source` (tên kết nối), `first_seen`, `last_seen`, `gone_at` | Khóa `(tenant_id, id)`. Không mang mức tin. Biến mất thì đặt `gone_at`, không xóa, để còn điều tra sự cố cũ. |
| `topo_edge` | `src`, `rel`, `dst`, `how`, `source`, `valid_from`, `valid_to`, `last_seen` | `valid_to` NULL = đang đúng. Cạnh đổi thì đóng cạnh cũ, mở cạnh mới, không ghi đè. |
| `topo_scan` | `started_at`, `finished_at`, `reason`, `result` (JSON theo nguồn: số thực thể, cạnh mở/đóng, tầng bị bỏ qua) | Một dòng mỗi lần quét, ghi khi quét xong. |

Kiểu thực thể và khóa (tạm, đổi theo data model chung của nhóm Cloud Operations khi có):

| Kiểu | Khóa `id` | Tầng vẽ | Nguồn |
|---|---|---|---|
| `k8s.cluster` | `k8s.cluster:<kết nối>` | 0 Cluster | tên kết nối k8s |
| `app.route` | `app.route:<kết nối k8s>/<ns>/<httproute>` | 1 Route | `get httproute` (hostnames, backendRefs) |
| `app.service`, `app.peer` | `app.service:<kết nối prometheus>/<ns>/<service.name>`, `app.peer:<kết nối prometheus>/<tên nút ảo>` | 2 Ứng dụng | nút thật và nút ảo (DB, cache, service chưa instrument) của service graph |
| `k8s.service`, `k8s.workload` | `k8s.service:<kết nối>/<ns>/<tên>`, `k8s.workload:<kết nối>/<ns>/<deployment\|statefulset\|daemonset\|cluster>/<tên>` | 3 | `get svc`; ownerRef của pod |
| `k8s.pod` | `k8s.pod:<kết nối>/<ns>/<tên>` | 4 Pod | `get pods -A` |
| `k8s.node`, `k8s.pvc` | `k8s.node:<kết nối>/<tên>`, `k8s.pvc:<kết nối>/<ns>/<tên>` | 5 | `get nodes`, `claimRef` của PV |
| `os.server`, `k8s.pv` | `os.server:<uuid>`, `k8s.pv:<kết nối>/<tên>` | 6 | `/servers/detail`, `get pv` |
| `os.volume` | `os.volume:<uuid>` | 7 | `/volumes/detail` |
| `os.hypervisor`, `os.backend` | `os.hypervisor:<host>`, `os.backend:<host>` | 8 Hạ tầng | trường admin của server và volume |
| `os.project` | `os.project:<id>` | không vẽ | `tenant_id` của server |

Quan hệ: `runs_on`, `uses`, `calls` (đi xuống tầng dưới; `calls` là bên gọi → bên bị gọi) và `member_of` (node → cluster, server → project).
`how` = `api` (tham chiếu thẳng trong dữ liệu API), `trace` (từ trace: service graph, `k8s.pod.name` của span) hoặc `match` (suy ra từ IP trùng, luôn là gợi ý).

| Cạnh | Cách có | `how` |
|---|---|---|
| node → máy ảo | `spec.providerID` = `openstack:///<uuid>` và máy ảo đã có; không thì trùng InternalIP với IP của máy ảo | `api` / `match` |
| máy ảo → hypervisor | `OS-EXT-SRV-ATTR:hypervisor_hostname` (cần admin) | `api` |
| máy ảo → volume | `os-extended-volumes:volumes_attached`, `attachments` của volume | `api` |
| volume → backend | `os-vol-host-attr:host`, bỏ phần `#pool` (cần admin) | `api` |
| PV → volume | `spec.cinder.volumeID`, hoặc `csi.volumeHandle` khi driver là cinder | `api` |
| PVC → PV, pod → PVC, pod → node | `claimRef` của PV; `spec.volumes`, `spec.nodeName` của pod | `api` |
| workload → pod (`runs_on`) | ownerRef của pod; ReplicaSet bỏ đoạn `-<pod-template-hash>` thành Deployment; pod của Job không tính | `api` |
| service k8s → workload (`uses`) | EndpointSlice của service trỏ tới pod của workload | `api` |
| route → service k8s (`uses`) | `backendRefs` của HTTPRoute | `api` |
| service ứng dụng → service ứng dụng hoặc nút ảo (`calls`) | `increase(traces_service_graph_request_total[6h]) > 0`, bên gọi phải có `client_k8s_namespace_name` | `trace` |
| service ứng dụng → workload (`runs_on`) | API Tempo `/api/v2/search/tag/resource.k8s.pod.name/values` lọc theo `service.name` và namespace, rồi workload của pod đó | `trace` |
| nút ảo → service k8s (`uses`) | tên nút là DNS `<svc>.<ns>[.svc…]` / là ClusterIP | `api` / `match` |

### Thu thập

- **Nguồn:** kết nối dùng chung (`scope='tenant'`), đang bật, template `k8s`, `openstack` hoặc `prometheus`. Thứ tự OpenStack → k8s → Prometheus
  (`ORDER`): cạnh node → máy ảo cần máy ảo đã có, tầng ứng dụng cần pod và service k8s đã có.
- **Cách gọi:** `gateway._execute` trực tiếp bằng tài khoản bot của tenant, mỗi lệnh ghi `tool_call_audit` với quyết định `system`.
  Không qua ma trận hay classifier vì chỉ dùng công cụ đọc (`api_read`, `kubectl_read`, `query`). Công cụ đó tắt thì nguồn báo lỗi, nguồn khác vẫn quét.
- **OpenStack:** `all_tenants=1`, phân trang bằng `marker`, 1000 bản ghi × tối đa 20 trang. Tầng hypervisor và backend là best effort:
  không thấy trường của admin thì ghi tầng đó "bỏ qua: không có quyền admin", các tầng khác vẫn dựng.
- **Kubernetes:** `get nodes`, `get pv` với `custom-columns`. `get pods`, `svc`, `endpointslices`, `httproute` cả cụm (`-A`) với jsonpath nối bằng `|`,
  vì `custom-columns` đệm khoảng trắng nên vượt giới hạn output 20k ký tự (devtest 164 pod: 30k so với 18k). Output vẫn bị cắt thì đọc lại theo
  từng namespace (tối đa 100); chỉ namespace đọc đủ mới đánh dấu thực thể biến mất. Cụm không có Gateway API thì tầng route bị bỏ qua.
- **Tầng ứng dụng** (`_scan_app`, nguồn là kết nối Prometheus): service graph mà Tempo metrics-generator ghi vào Prometheus (cấu hình Tempo ở
  repo chart, `TOPOLOGY-PLAN.md` giai đoạn E), tối đa 200 cạnh. Nút có `server_k8s_namespace_name` là service thật, không có là nút ảo.
  Tempo tìm bằng service mang nhãn `app.kubernetes.io/name=tempo` có cổng 3200, đọc qua `kubectl get --raw …/services/<tempo>:3200/proxy/…`.
  SA đọc của aiops không có `services/proxy` (nhạy cảm, `k8s_rbac.SENSITIVE`), nên cần Role riêng giới hạn `resourceNames` đúng service đó.
  Không có metric thì tầng `app` bị bỏ qua; không đọc được Tempo thì chỉ thiếu cạnh service → workload.
- **Lịch** (`due`, gọi từ vòng cảnh báo 15 s): lần đầu; 6 giờ một lần (`FULL_HOURS`); hoặc có sự cố mở mới sau lần quét gần nhất
  mà lần đó đã cách ≥ 15 phút (`INCIDENT_MINUTES`). Mỗi tenant một luồng quét một lúc. Tenant admin bấm quét ngay ở tab Sự cố (`POST /api/topology/scan`).
- **Ghi** (`_store`, một giao dịch mỗi nguồn): thực thể upsert; cạnh giống thì cập nhật `last_seen`, khác thì đóng cũ mở mới.
  Chỉ loại thực thể **liệt kê đủ** (không bị cắt trang hay cắt output) mới bị đánh dấu `gone_at` khi vắng, kèm đóng mọi cạnh của nó.
- **An toàn:** tên không khớp `SAFE` (chữ tự do do người đặt) thì không lưu làm tên. Kết quả quét chỉ được code đọc, không đưa vào LLM.

### Mức tin của một cạnh tại thời điểm `t` (`trust`)

1. `how='match'` → gợi ý.
2. `valid_from > t` hoặc `valid_to ≤ t` → gợi ý (cạnh chưa có hoặc đã đổi lúc đó).
3. `last_seen` cách `t` trong ngưỡng của loại cạnh → **tin cậy**; quá ngưỡng → gợi ý.

| Cạnh | Ngưỡng (`TRUST_HOURS`) |
|---|---|
| pod → node, pod → PVC, workload → pod | 15 phút |
| service k8s → workload, route → service k8s, nút ảo → service k8s, service ứng dụng → workload | 24 giờ |
| service ứng dụng → bên bị gọi | 7 giờ (chu kỳ quét + 1) |
| node → máy ảo, PVC → PV, PV → volume | 24 giờ |
| máy ảo → host, máy ảo → volume, volume → backend | 7 giờ (chu kỳ quét + 1) |
| node → cluster, máy ảo → project | 7 ngày |
| loại khác | 1 giờ |

Chưa có cạnh nào hiệu lực tại `t` (chưa quét tới lúc đó) thì dùng cạnh đang mở, và bước 2 đánh dấu nó là gợi ý.
Cạnh gợi ý kèm lệnh đọc lại (`kubectl_read get node|pv|pvc|<kind workload>|httproute …`, `get endpointslices -l kubernetes.io/service-name=…`,
`api_read /servers/<id>`, `/volumes/<id>`, `query` service graph 15 phút gần nhất của service hoặc nút ảo).

### Ánh xạ cảnh báo → thực thể (`start_points`, tính lúc đọc)

Bỏ nhãn của exporter trước (`target_labels`), rồi thử theo thứ tự: nhãn `node` → `instance` (tên hoặc IP của node, rồi IP của máy ảo)
→ `persistentvolumeclaim` + `namespace` → `pod` + `namespace` (pod đã quét) → `deployment`|`statefulset`|`daemonset` + `namespace` (workload).
Pod chưa quét thì trả lệnh `get pod -o wide` để agent tìm node.

### Dùng ở đâu

| Nơi | Hàm | Làm gì |
|---|---|---|
| Công cụ agent `data.topology` (đọc, chạy local) | `neighbors` | Từ nhãn cảnh báo hoặc `entity`, đi xuống (theo `runs_on`, `uses`, `calls`) tại `at`: chuỗi cạnh kèm mức tin, thực thể khác dùng chung host/backend/máy ảo (tối đa 20), lệnh `verify` (tối đa 10), tầng bị bỏ qua. Prompt điều tra sự cố gọi nó đầu tiên với `at` = lúc cảnh báo bắt đầu. |
| Công cụ `data.recent_changes` | `changes` | Thêm `topology_changes`: cạnh mở hay đóng trong khoảng thời gian (pod chuyển node, VM migrate, volume gắn lại), không tính lần đầu thấy thực thể. |
| Trang sự cố, thẻ Topology | `incident_view` (`GET /api/incidents/{id}/topology`) | Đồ thị theo tầng tại lúc cảnh báo đầu tiên bắt đầu: thực thể của cảnh báo, tầng dưới (5 bước), cluster; phần còn lại gộp thành nhóm có đếm; thực thể đang bị cảnh báo ở sự cố khác vẽ kèm đoạn nối; tầng ứng dụng phụ thuộc vào pod, workload, service k8s, nút ảo đang vẽ (đi ngược lên 4 bước, tối đa 30 nút, `_impact`), không đi lên từ node. Vai trò nút: `suspect` > `alert` > `other_alert` > `common` > `impact` > `path`, `aggregate`. Giao diện `topologyGraph` trong `app.js`. |
| Thẻ Mức độ | `blast` | Từ thực thể nghi gây lỗi đi ngược lên 8 bước (`UP_DEPTH`, gồm cả `calls`), tới workload, route, service ứng dụng: đếm theo loại và số project, hiện là gợi ý cho người đánh giá S1–S4. |
| Gom cảnh báo (`incidents/grouping.py`) | `infra_match` | Phương thức `infra` ("tầng dưới chung", điểm 0,85): cùng thực thể, hoặc cùng tầng dưới **đặc hiệu**. Chạy sau luật nhãn và quan hệ k8s, trước AI. Tự gắn cảnh báo mới (`match`) và tự gộp sự cố (`auto_merge`) chỉ khi mọi cạnh trên đường nối tin cậy; có cạnh gợi ý thì chỉ thành gợi ý gộp (`suggestions`). Phương thức `topology` của grouping là quan hệ nhãn k8s (cùng node, cùng workload), không dùng module này. |
| Tab Sự cố, thẻ trạng thái | `last_scan`, `sources` (`GET /api/topology/status`) | Nguồn, lần quét gần nhất, tầng bị bỏ qua và vì sao, số thực thể theo loại. |

### Nghi gây lỗi và "đặc hiệu"

`suspects` chọn thực thể nghi gây lỗi, luôn ghi là "nghi" kèm lý do:

1. Mắt xích 5 Whys sâu nhất có bước căn cứ đọc tới một thực thể trong topology (`step_entities` nhận `api_read /servers|volumes/<id>`,
   `kubectl get|describe|top node|pv|pvc|pod|deploy|sts|ds …`).
2. Không có thì xét tầng dưới của thực thể bị cảnh báo, gần nhất trước. Chỉ xét tầng dưới mà từ 2 thực thể bị cảnh báo trở lên đi tới,
   hoặc có từ 2 thực thể cùng loại đang bị cảnh báo, hoặc chính nó đang có cảnh báo. Tầng đó phải **đặc hiệu** (`specific`): chính nó đang có cảnh báo, hoặc trong các thực thể cùng loại
   phụ thuộc vào nó (tới 8 bước), từ 2 và từ 80% (`SPECIFIC_SHARE`) trở lên đang bị cảnh báo, tính cả cảnh báo ở sự cố khác đang mở.
   Dùng chung một backend hay host lớn là bình thường nên không đủ để nghi. Đường nối có cạnh gợi ý thì lý do ghi "cần kiểm chứng".

### Giới hạn hiện tại

Đây là khoảng trống chưa làm, không phải quyết định giữ nguyên:

- Chưa có khai tay, tầng vật lý (`dc.host`, `dc.rack`), khách hàng ↔ project.
- Chưa có màn Topology riêng (B4); chỉ có đồ thị trên trang sự cố và thẻ trạng thái quét. Giao diện chưa có kiểu riêng cho vai trò `impact`.
- Cạnh ngang chỉ có ở service gửi trace (devtest: `cmp-backend`); route của Ingress (không phải HTTPRoute) chưa quét; RED trên từng cạnh chưa
  hiện ở đồ thị, agent lấy qua lệnh `verify`.
- Nút ảo đặt tên theo thuộc tính của span: `localhost` hay tên master của Redis Sentinel (`mymaster`) không nối được xuống service k8s.
- Ngưỡng `TRUST_HOURS` và `SPECIFIC_SHARE` chưa được người vận hành từng tầng xác nhận, chưa kiểm trên sự cố thật.
- Trạng thái "đang quét" giữ trong bộ nhớ. Khởi động lại giữa lần quét thì lần đó không ghi `topo_scan`, vòng sau tự quét lại.

## 9. LLM

- Provider (`llm.py`): Anthropic (kể cả relay), OpenAI/tương thích OpenAI, và heuristic (không mạng, kết quả xác định, dùng cho test và khi chưa có key).
  Cấu hình chọn ở tab Cài đặt (`vault.py`, `llm_profile`), mã hóa khi lưu.
- Hai hạng model: mạnh (`AIOPS_MODEL_STRONG`) cho agent, Reflector, Curator, báo cáo; nhanh (`AIOPS_MODEL_FAST`) cho router, classifier, agent con.
- Mỗi lần gọi gắn mục đích (`agent`, `auto_mode`, `route`, `reflect`, `curate`, `incident_report`…) và ghi `llm_call`.
  Quota và chi phí tính bằng token quy đổi (cache read 0,1×, output 5×).

## 10. Dữ liệu

Schema ở `aiops/db.py`; migration chạy lúc khởi động, phải chạy lại được nhiều lần. Nhóm bảng:

| Nhóm | Bảng |
|---|---|
| Tổ chức, người dùng | `org`, `tenant`, `app_user`, `membership`, `session`, `user_profile` |
| Hội thoại, L0 | `conversation`, `episode`, `tool_result`, `llm_call` |
| Tri thức | `knowledge_unit`, `ku_fts`, `ku_edge`, `ku_event`, `entity_alias`, `ku_consolidation`, `ku_merge_proposal`, `ku_dedup_seen`, `ku_lint`, `source_doc`, `skill`, `compile_run`, `golden_task`, `learned_tool` |
| Công cụ, gateway | `connection`, `tool_registry`, `approval_request`, `approval_grant`, `tool_call_audit`, `change_record` (lệnh ghi chờ kiểm tra sau khi chạy), `undo_evidence` |
| Sự cố | `alert_event`, `incident`, `incident_event`, `incident_action`, `incident_task`, `investigation_review`, `incident_notice` |
| Topology (mục 8) | `topo_entity`, `topo_edge`, `topo_scan` |
| Cấu hình, khác | `app_setting`, `app_secret`, `llm_profile`, `job`; `sim_state` còn trong schema nhưng không mã nào dùng |

## 11. Giao diện

`aiops/static`: `index.html`, `app.js` (khung trang, các màn), `chat.js` (chat, thẻ duyệt), `style.css`. JS thuần, không bước build.

Bố cục gồm dải điều hướng bên trái (mở rộng được), chat luôn có mặt, và khung làm việc bên phải cho màn đang mở (sự cố, tri thức, công cụ…).
Khi chỉ có chat, chat chiếm cả màn hình. Mở một màn thì chat thu thành cột trái (mặc định 400px). Cột này thu gọn được, kéo thanh ngăn để đổi độ rộng (`--chat-w`). Dưới 1000px chat và khung làm việc thay nhau hiện. Đổi bố cục đi qua `morph()` (View Transitions, bỏ qua khi giảm chuyển động hoặc ≤760px). Cập nhật DOM nằm trong callback nên chạy sau một khung hình, còn `state` đổi ngay.
`render()` chỉ dựng lại phần thay đổi: đổi màn dựng lại khung làm việc, đổi hội thoại dựng lại chat. Nhờ vậy lượt đang stream không mất khi xem màn khác.
`renderShell()` của các màn chỉ tải lại khung làm việc, `buildShell()` dựng lại cả trang.
URL: `#/t/<tenant>/chat[/<hội thoại>]`, hoặc `#/t/<tenant>/<màn>[/<sub>[/<sub2>]][?c=<hội thoại>]`.
Trang sự cố có 3 tab: Diễn biến / Nguyên nhân / Xử lý (`sub2`). Đầu trang, tóm tắt sự cố và nút "việc đang chờ" luôn hiện trên thanh tab.
Nút gọi việc chạy lâu dùng `jobBtn`/`jobNote` trong `app.js` (theo dõi bảng `job`). Quy ước DOM ở `CLAUDE.md`, mục UI.

## 12. Triển khai

- `docker compose up -d --build`: image `aiops:local` từ `python:3.12-bookworm`, kèm kubectl, helm 3.19, helm-diff, helm-drift; volume `aiops-data`.
  Mạng nội bộ dùng mirror qua biến trong `.env` (gitignore).
- Hoặc `deploy/install.sh`: systemd service `aiops` sau Caddy (HTTPS).
- Healthcheck `/api/health`. API docs `/api/docs`.

## 13. Bất biến

Sửa mã mà phá một dòng dưới đây là đổi thiết kế, phải được chủ dự án đồng ý và ghi lại ở đây cùng `docs/PLAN.md`.

- Mọi lệnh công cụ đi qua `gateway.invoke`; công cụ chưa đăng ký bị chặn.
- Classifier của auto mode không đọc kết quả công cụ hay lời agent.
- Overlay của tenant chỉ siết. Prod R2+ luôn cần người.
- Lệnh ghi tự chạy phải có hoàn tác do code dựng từ snapshot, không do model viết.
- Episode chỉ ghi thêm. Thay đổi KU ghi `ku_event`.
- System prompt cố định theo tenant; lịch sử phát lại chỉ nối thêm. Đổi prompt hay danh sách công cụ làm mỗi tenant mất cache một lần.
- Playbook dựng xác định từ KU; golden task không được giảm (mốc 0,9).
- Agent con chỉ đọc. Luồng điều tra sự cố chỉ đọc.
- Một worker. Trạng thái cần sống qua F5 hay khởi động lại phải nằm trong DB.
- Không ghi IP, host, tên dịch vụ nội bộ vào file trong repo.

## 14. Tài liệu chi tiết

| Tài liệu | Nội dung |
|---|---|
| `README.md` | Chạy cục bộ, Docker, biến môi trường, bật LLM |
| `docs/PLAN.md` | Ánh xạ thiết kế gốc → mã, quyết định kỹ thuật và điểm khác thiết kế gốc |
| `docs/TOOLS.md` | Template, kết nối, gateway, hoàn tác, Kubernetes, Helm, OpenStack, thêm template mới |
| `docs/CONTEXT-PLAN.md` | Hội thoại, prompt cache, cách đưa tri thức vào lượt |
| `docs/INCIDENTS-PLAN.md`, `docs/INCIDENTS-REFACTOR.md` | Sự cố: kế hoạch, mô hình dữ liệu, module |
| `docs/TOPOLOGY-PLAN.md` | Topology nhiều tầng |
| `docs/IMPROVEMENTS.md` | Nhật ký cải tiến theo đợt |
