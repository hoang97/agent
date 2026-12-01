# Nhật ký cải tiến

Mỗi đợt ghi: vấn đề phát hiện, cách phát hiện, thay đổi, commit liên quan.

## Đợt 0 — 2026-11-10: khởi tạo

Dựng MVP theo `docs/PLAN.md`.

## Đợt 1 — 2026-11-10: sửa lỗi từ kiểm thử tự động

| Vấn đề | Phát hiện bằng | Thay đổi |
| --- | --- | --- |
| `git merge` của Compiler chạy thiếu `core.autocrlf=false`, cây làm việc bị bẩn nên `git revert` thất bại | `test_rollback_with_git_revert` | Mọi lệnh git đi qua `_git_proc` |
| Phản hồi sau khi đã học làm bộ đếm hữu ích tăng hai lần | Rà soát luồng học, thêm `test_feedback_after_learning_does_not_double_count` | Mỗi episode chỉ tính một lần cho mỗi KU, đối chiếu `ku_event` |
| File có thể bị đổi sang CRLF, làm `install.sh` hỏng trên Ubuntu | Cảnh báo git trên Windows | Thêm `.gitattributes` ép LF |

## Đợt 2 — 2026-11-10: triển khai thử

- Server Ubuntu 24.04 đã có RustDesk và Docker; ứng dụng chạy riêng bằng systemd service `aiops` sau Caddy, nghe `127.0.0.1:8000`.
- Chỉ cần cổng 443 mở từ ngoài: Caddy lấy chứng chỉ bằng thử thách TLS-ALPN, không cần cổng 80.
- `httpx` không còn đi kèm SDK `anthropic` 2.x nên kiểm thử trọn vòng trên server dùng virtualenv tạm riêng.
- Cookie `Secure` khiến client HTTP không gửi lại phiên, nên kiểm thử trên server chạy bản tạm với `AIOPS_COOKIE_SECURE=0` và dữ liệu riêng, xóa sau khi xong.

## Đợt 3 — 2026-11-10: HTTPS công khai

- Sau khi mở cổng 443, Caddy vẫn thử HTTP-01 qua cổng 80 đang đóng và gây thêm lần xác thực thất bại. `deploy/Caddyfile` nay tắt thử thách HTTP, chỉ dùng TLS-ALPN.
- Đã lấy được chứng chỉ Let's Encrypt cho `remote171.duckdns.org`; từ ngoài `/` trả 200, `/api/health` trả 200, `/api/me` khi chưa đăng nhập trả 401.

## Đợt 4 — 2026-11-11: đổi mật khẩu

- Mật khẩu ban đầu cần xoay vòng được sau khi bàn giao. Thêm `POST /api/auth/password` và tab Tài khoản: bắt buộc mật khẩu hiện tại, tối thiểu 12 ký tự, giới hạn số lần nhập sai, đăng xuất các phiên khác.

## Đợt 5 — 2026-11-11: nhập LLM key trên giao diện

- Tab Cài đặt cho org admin: key được kiểm tra bằng Models API trước khi lưu, mã hóa Fernet trong bảng `app_secret`, API chỉ trả 4 ký tự cuối.
- Khóa chủ `AIOPS_SECRET_KEY` nằm trong `/etc/aiops/aiops.env`, ngoài thư mục dữ liệu, để bản sao DB không kèm khóa giải mã.
- Thứ tự dùng key: giao diện → biến môi trường → chế độ heuristic.

## Đợt 6 — 2026-11-11: hỗ trợ relay tương thích Anthropic

- Form LLM thêm Base URL và loại xác thực (API key hoặc Auth token), cũng đọc `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN` từ môi trường.
- Base URL chỉ nhận HTTPS tới địa chỉ công khai, vì server gửi credential tới đó.
- Với relay: kiểm tra bằng một tin nhắn ngắn thay cho Models API, và không gửi beta server-side fallback.

## Đợt 7 — 2026-11-11: hỗ trợ OpenAI và dịch vụ tương thích

- Thêm `OpenAIProvider` dùng Chat Completions; form LLM có chọn nhà cung cấp và tên model (cũng áp dụng cho relay Anthropic).
- Dịch vụ tương thích không hỗ trợ `json_schema` thì tự chuyển sang đưa schema vào chỉ dẫn.
- Đầu ra của Router, Reflector, Curator được kiểm lại trước khi ghi, vì không phải dịch vụ nào cũng ép đúng schema.

## Đợt 8 — 2026-11-11: giao diện chat

- Thay tab Agent bằng giao diện chat: thanh bên chứa lịch sử hội thoại, đổi tên, xóa; câu trả lời stream qua SSE; nút dừng; Markdown, bảng, khối code có nút sao chép; đánh giá, sửa đầu ra, gửi lại; bố cục mobile. Các trang quản trị chuyển vào thanh bên.
- Hội thoại nhiều lượt: bảng `conversation`, `episode.conversation_id`, lịch sử nạp theo ngân sách cố định, gồm kết quả các lệnh được duyệt sau đó. Xóa hội thoại chỉ ẩn khỏi danh sách, episode vẫn là nhật ký bất biến.
- Nội dung untrusted nằm trong lịch sử làm các lượt sau của hội thoại đó bị ép hỏi, vì nó vẫn có thể lái kế hoạch của agent.
- Markdown dựng thành nút DOM, không dùng innerHTML.
- Sửa lỗi phát hiện khi kiểm thử giao diện: lệnh đã duyệt nhưng chạy lỗi vẫn hiện như thành công.
- Caddy không nén và không đệm `/api/chat`.

## Đợt 9 — 2026-11-11: chuẩn hóa danh mục công cụ

- Danh mục chuyển từ mã Python sang manifest YAML trong `aiops/catalog` (mỗi file một MCP server). Handler tách sang `aiops/backends`. Hướng dẫn ở `docs/TOOLS.md`.
- Manifest được kiểm tra chặt khi khởi động và bằng `python -m aiops.tools`: khóa lạ, enum, handler, schema, trùng tên. Mức rủi ro tối thiểu tính từ metadata, không được khai thấp hơn. Công cụ chưa phân loại bị coi là destructive. Annotation MCP chỉ sinh cảnh báo.
- Danh mục tự đồng bộ vào mọi tenant khi khởi động. Trước đây tenant đã có không nhận được công cụ mới. Công cụ mới mặc định tắt, công cụ bị gỡ chuyển trạng thái removed và bị chặn.
- Tenant được siết theo môi trường, vai trò và mức rủi ro (chỉ nâng). Agent chỉ thấy công cụ người yêu cầu được dùng. Gateway kiểm lại ở mọi lệnh và lúc duyệt.
- Bỏ quyền hạ mức rủi ro của org admin qua giao diện: muốn hạ thì sửa manifest và review trong git.

## Đợt 10 — 2026-11-11: nhiều công cụ cùng lúc, công cụ tự học, cá nhân hóa

- **Song song:** các lệnh trong một lượt chạy song song (tối đa 4), mỗi lệnh qua gateway và audit riêng. Kết quả chưa tin cậy chỉ ảnh hưởng các lượt sau. Thêm máy chủ `mcp-sql` mô phỏng, và `k8s.exec` chạy được `psql`/`mysql` trong pod.
- **Công cụ học được:** chuỗi bước tự đề xuất khi lặp lại thành công từ 3 lần, hoặc lưu từ chat. Mỗi bước vẫn qua gateway; công cụ tenant cần admin duyệt; tự tắt khi tỷ lệ thành công thấp. Bài học về từng công cụ được nạp kèm danh sách công cụ.
- **Cá nhân hóa:** chỉ dẫn riêng, phong cách trả lời, môi trường mặc định. Ký ức cá nhân học từ câu kiểu "tôi thích…", tự kích hoạt, chỉ chủ sở hữu thấy và xóa được.
- **Sửa lỗi rò tri thức:** ký ức cá nhân và tri thức riêng của dự án không còn bị biên dịch vào playbook chung. Curator chỉ so KU trong cùng phạm vi.
- **Lỗi phát hiện khi thử giao diện:** truy vấn chạy song song bị coi như chạy nối tiếp khi kiểm tra nội dung ngoài; bước con của công cụ học được bị ép hỏi sai; tên công cụ tiếng Việt bị mất ký tự.

## Đợt 11 — 2026-11-11: tự duyệt lệnh

- **Theo yêu cầu của chủ dự án:** người dùng tự duyệt lệnh công cụ của mình ngay trên thẻ trong chat hoặc ở trang Duyệt lệnh, một xác nhận là đủ. Đây là điểm khác tài liệu kiến trúc.
- **Giữ nguyên:**
  - luật chặn cứng và ô chặn của ma trận;
  - bắt buộc nêu lý do khi từ chối (lý do thành bài học);
  - kiểm tra lại quyền công cụ lúc duyệt;
  - audit ghi đúng người duyệt.
- **Thay đổi công cụ dùng chung vẫn cần admin:** cấu hình danh mục và công cụ học được của tenant.
- **Công tắc `self_approve` theo tenant:** mặc định bật; tắt thì quay về luật cũ.
- **Lỗi thấy khi thử giao diện:** lệnh duyệt xong nhưng chạy lỗi vẫn báo "Đã chạy lệnh". Giờ thông báo báo lỗi, và thẻ duyệt làm nổi bật khi lần chạy thử đã thất bại.

## Đợt 12 — 2026-11-11: công cụ thật từ template và kết nối

- **Bỏ mô phỏng:** xóa toàn bộ backend mô phỏng (`aiops/backends`) và danh mục cố định (`aiops/catalog`).
- **Template:** 7 template trong `aiops/templates`: Kubernetes, Grafana, Elasticsearch/Kibana, Web, HTTP API, PostgreSQL, MySQL. Connector trong `aiops/connectors` gọi REST API, WebSocket exec và driver CSDL thật.
- **Kết nối:**
  - Template cộng tham số riêng, gắn tenant (admin quản lý) hoặc cá nhân (chính chủ quản lý), và gắn môi trường.
  - Secret mã hóa, không trả lại client.
  - Công cụ đọc bật sẵn, công cụ ghi mặc định tắt.
- **Lớp mạng `aiops/net.py`:** chặn loopback, link-local, metadata; mạng nội bộ cần org_admin; ghim IP chống DNS rebinding; không tự theo redirect; giới hạn kích thước và thời gian.
- **Phân quyền:** công cụ cá nhân chỉ chủ sở hữu dùng. Luật chặn khớp cả tên theo template (`k8s.exec`) cho mọi kết nối. Lệnh chờ duyệt không chạy được nếu kết nối bị tắt hoặc gỡ sau đó.
- **Dữ liệu cũ:** công cụ mô phỏng còn trong DB tự chuyển removed khi khởi động; công cụ học được dựa trên chúng bị chặn.
- **Test:** chạy connector thật trên hạ tầng giả ở tầng HTTP (`tests/fakes.py`) và SQLite.
- **Lỗi phát hiện khi gọi Internet thật:** TLS dùng kho chứng chỉ hệ thống nên lỗi trên Windows; nay dùng bộ CA của certifi. Ngoài ra, tên công cụ học được từng kích hoạt nhầm từ khóa của công cụ khác trong planner heuristic.
- **Lưu ý về lịch sử commit:** các commit từ `6de5c6d` đến `fd1f497` không chạy được riêng lẻ, vì việc xóa phần mô phỏng lọt vào commit đầu tiên. Trạng thái chạy đúng là `3b6dc4a`. Muốn hoàn tác đợt này thì revert cả dải `git revert --no-commit 6de5c6d^..3b6dc4a`.

## Đợt 13 — 2026-11-11: LLM-as-judge cho episode chưa có kết quả

- **Vấn đề:** `outcome` chỉ suy từ trạng thái công cụ, nên lượt chat không gọi công cụ giữ `unknown`. Reflector thiếu tín hiệu, còn KU đã nạp cho các lượt đó không bao giờ được cộng điểm hữu ích. Tài liệu kiến trúc yêu cầu Reflector tự chấm khi chưa có kết quả.
- **Thay đổi:** trước khi phản tư, episode `unknown` được model mạnh chấm thành success / partial / failure, ghi `outcome_src='llm_judge'`. Judge trả `unknown` hoặc giá trị lạ thì giữ nguyên. Chế độ heuristic không chấm.
- **Không chấm:** lượt bị dừng, lượt còn lệnh chờ duyệt, và episode đã có kết quả (từ công cụ hoặc người dùng). Phản hồi người dùng gửi cùng lúc không bị ghi đè.
- **An toàn:** episode có nội dung untrusted mà judge chấm thành công thì không cộng điểm hữu ích cho KU đã dùng, vì nội dung đó có thể lái lời chấm.
- **README:** ghi rõ cần Python 3.10 trở lên; Python 3.9 không cài được.

## Đợt 14 — 2026-11-11: Docker Compose và lấy danh sách model

- **Docker Compose:** thêm `Dockerfile`, `docker-compose.yml`, `.dockerignore`. Image gốc kéo qua registry nội bộ, pip cài qua Nexus, vì ở mạng nội bộ đường Internet trực tiếp tới PyPI và mirror Debian quá chậm (pip timeout, `apt-get update` treo). Dùng bản `python:3.12-bookworm` đầy đủ vì có sẵn `git`, khỏi cần apt.
- **Lấy danh sách model:** tab Cài đặt có nút "Lấy danh sách model", gọi `POST /api/settings/llm-models` (org admin) rồi gợi ý tên model cho hai ô model. Dùng Models API của Anthropic (tự lật trang) hoặc OpenAI. Endpoint không hỗ trợ liệt kê thì báo để nhập tay.
- **An toàn:** ô key để trống thì dùng key đang lưu, nhưng chỉ khi nhà cung cấp và Base URL trùng cấu hình đã lưu; nếu không, đổi Base URL là gửi được key đã lưu tới máy chủ khác. Base URL vẫn qua kiểm tra HTTPS và địa chỉ công khai. Phản hồi không chứa key.

## Đợt 15 — 2026-11-11: Kibana và thông báo lỗi kết nối

- **Phát hiện khi thử kết nối thật của người dùng:** kết nối "Kibana staging" báo `HTTP 302 : ` vì URL là Kibana, còn connector gọi API của Elasticsearch nên bị chuyển sang `/login`. Kết nối PostgreSQL báo `ConnectionTimeout` mà không rõ lý do: host `postgres-cluster-rw.postgres-cluster` là tên dịch vụ Kubernetes, còn DNS của mạng văn phòng lại phân giải nó ra một IP công khai.
- **Kibana:** connector Elasticsearch nhận ra Kibana (header `kbn-name` hoặc chuyển hướng tới `/login`) rồi gửi lệnh qua Console proxy `/api/console/proxy`. Với Elasticsearch thường, mỗi lệnh vẫn chỉ gửi một lần.
- **Lỗi dễ hiểu hơn:** lỗi 3xx nói rõ bị chuyển hướng tới đâu. Lỗi kết nối CSDL nêu `host:port` và lỗi của driver. Tên máy có dạng `service.namespace` hoặc `*.svc` thì có thêm gợi ý rằng tên đó chỉ phân giải được trong cluster.

## Đợt 16 — 2026-11-11: kết nối Kubernetes bằng kubeconfig

- **Theo yêu cầu của chủ dự án:** template `k8s` nhận nội dung kubeconfig (field `kubeconfig`, secret nhiều dòng) và `context` tùy chọn. `api_url` và `token` không còn bắt buộc; điền tay thì được ưu tiên hơn giá trị trong kubeconfig, ví dụ khi `server` trong kubeconfig là địa chỉ mà máy chủ aiops không tới được.
- **Hỗ trợ:** token, chứng chỉ client (mTLS), `certificate-authority-data`, `insecure-skip-tls-verify`. Không chạy được `exec`/`auth-provider` (aws, gcloud, oidc) vì máy chủ không được chạy lệnh ngoài; kubeconfig trỏ tới file trên máy cũng bị từ chối. Cả hai trường hợp đều báo rõ cách xử lý.
- **An toàn:** kubeconfig được mã hóa như mọi secret, không trả về giao diện. Địa chỉ `server` qua cùng lớp chống SSRF. Chứng chỉ client được ghi tạm với quyền 600 để nạp vào TLS, rồi xóa ngay.
- **Template:** thêm khóa `validate` để kiểm tra chéo các tham số khi tạo hoặc sửa kết nối, và kiểu field `secret_text`.
- **Lỗi thấy khi người dùng thử:** tạo kết nối bằng kubeconfig vẫn báo "cần api_url hoặc kubeconfig". File tĩnh trả về không có `Cache-Control` nên trình duyệt vẫn chạy `app.js` cũ: ô kubeconfig hiện thành ô một dòng, và giá trị bị gửi trong `params`, nơi server lặng lẽ bỏ qua secret. Nay file tĩnh trả `Cache-Control: no-cache` (vẫn nhận 304 nhờ ETag), và secret gửi nhầm trong `params` được nhận và lưu như secret.

## Đợt 17 — 2026-11-11: luồng duyệt lệnh

Phát hiện khi người dùng điều tra lỗi 500 qua Kibana thật: 6 lượt chat liên tiếp, lượt nào cũng chờ duyệt.

| Vấn đề | Thay đổi |
| --- | --- |
| "Cho phép trong 1 giờ" không có tác dụng: gateway bỏ qua grant khi có lý do ép hỏi, mà log từ `search_logs` làm cả hội thoại bị đánh dấu untrusted | Grant được vượt qua lý do untrusted theo cấu hình từng môi trường ở trang Công cụ & Chính sách (mặc định dev chỉ lệnh đọc, staging lệnh đọc khi tin cậy ≥ 0,5, prod không). Lý do ép hỏi khác (change freeze, đối tượng mới, quota) vẫn luôn phải hỏi |
| Duyệt xong agent dừng; người dùng gõ "đã duyệt", agent lại đặt truy vấn mới và lại phải chờ duyệt | Khi lượt mới nhất không còn lệnh chờ, agent tự chạy tiếp với kết quả đó; server chặn chạy tiếp hai lần |
| Kết quả lệnh đã duyệt vào lịch sử chỉ 300 ký tự đầu, agent không đọc được `request_id` | Lượt mới nhất nhận tới 24.000 ký tự kết quả, kèm tham số lệnh, bọc `<untrusted>` khi là log/web |
| Thẻ duyệt trong chat không hiện tham số; nhiều lệnh song song phải duyệt từng cái | Thẻ hiện tham số, kết quả thu gọn; nút "Chạy tất cả" và "Cho phép tất cả trong 1 giờ"; grant mới cấp chạy luôn các lệnh đọc cùng loại đang chờ |

## Đợt 18 — 2026-11-11: thử luồng duyệt trên trình duyệt với Kibana và Kubernetes thật

Điều tra lỗi 500 của svc-backend staging chạy trọn từ đầu tới nguyên nhân gốc (IaaS trả 409 Conflict, `clients/iaas/http.py` không map lại mã lỗi), không còn vòng lặp duyệt lại. Những gì thấy khi thử:

| Vấn đề | Thay đổi |
| --- | --- |
| Lệnh đọc R0 (`list_pods`) ở dev vẫn phải duyệt sau khi đọc log | Bảng cấu hình theo môi trường thêm cột "lệnh đọc tự chạy khi có nội dung untrusted" (`none` / `R0` / `R1`); mặc định dev R0, staging và prod không; prod tối đa R0 |
| Thẻ duyệt chỉ hiện khi lượt kết thúc | Thẻ hiện ngay khi lệnh chuyển sang chờ duyệt, nút duyệt hiện khi lượt xong |
| Agent chép lại `approval_id`, trạng thái, lý do chặn thành bảng | System prompt: giao diện đã có thẻ duyệt, chỉ nói ngắn lệnh nào chờ và để làm gì; sau khi duyệt agent tự được chạy tiếp |
| Nút "Tiếp tục" còn lại trên lượt đã được chạy tiếp, và hiện cả khi agent đang chạy | Ẩn nút khi lượt chạy tiếp bắt đầu, làm mới lượt gốc khi lượt chạy tiếp xong |

Còn mở: điểm tin cậy thực tế rất thấp (0,02–0,34 với hệ thống mới, chưa có Skill và tiền lệ), nên ngưỡng mặc định 0,5 của grant ở staging gần như không bao giờ đạt.

## Đợt 19 — 2026-11-11: đo token và lấy dữ liệu gọn

Số đo trên lượt thật "có bao nhiêu lỗi ERROR trong log svc-backend staging 1 giờ qua": **326.664 token trước, 22.774 token sau** (giảm 93%). Lượt cũ có một `search_logs` trả 228.574 ký tự và `list_indices` trả 22.019 ký tự, đổ thẳng vào context rồi bị gửi lại ở mọi bước.

- **Metrics token:** mỗi lần gọi LLM ghi vào bảng `llm_call` (mục đích, model, input, output, cache đọc/ghi); mỗi bước công cụ ghi `result_chars`. Trang Đo lường có token theo mục đích, tỷ lệ cache, công cụ trả kết quả lớn nhất và các lượt tốn nhất.
- **Prompt caching (Anthropic):** breakpoint ở system (phủ cả danh sách công cụ) và ở message cuối mỗi vòng; relay từ chối `cache_control` thì tự tắt và gửi lại. Relay của người dùng hỗ trợ caching.
- **Kết quả lớn thành result_id:** kết quả trên 6.000 ký tự được lưu ở bảng `tool_result` (chỉ người tạo đọc được, xóa sau 7 ngày); context nhận bản xem trước gồm các trường có sẵn và vài mẫu. Kết quả của lệnh chạy sau khi duyệt cũng vậy.
- **`_filter` cho mọi công cụ đọc:** path, where, fields, group_by, sort, limit, max_chars, chạy ở server trước khi vào context. Khi bản gốc lớn, kết quả có thêm `raw_result_id` để lọc lại mà không gọi lại hệ thống.
- **Kết nối nội bộ `data` cho mọi tenant:** `data.query` (R0, lọc trên result_id; không bị bắt duyệt vì nội dung untrusted vì không tác động ra ngoài) và `data.script` (R4, luôn cần duyệt): Python trong tiến trình con có rlimit CPU/RAM/ghi file/fork/fd và audit hook chặn open, socket, subprocess, os.*, import ngoài danh sách. Thẻ duyệt hiện code giữ nguyên xuống dòng.
- **Connector Elasticsearch** trả `_source` dạng object, chỉ cắt từng chuỗi dài. Trước đây cả `_source` bị dồn thành chuỗi JSON rồi cắt, nên không lọc hay parse được (thấy khi chạy `data.script` thật: 100/100 bản ghi không parse được).
- **Công cụ học được** giữ `_filter` trong tham số các bước; bỏ qua bước `data.*` vì chúng gắn với result_id của một lượt.

## Đợt 20 — 2026-11-11: công cụ chuẩn hóa do agent đề xuất, đếm phía máy chủ

| Lượt thật (log svc-backend staging) | Token xử lý | Lệnh công cụ | Ghi chú |
| --- | --- | --- | --- |
| Trước đợt 19 | 326.664 | 7 | `search_logs` 228.574 ký tự vào context |
| Sau đợt 19 | 22.774 (+ lượt chạy tiếp) | 4 | `_filter`, result_id |
| Dùng lại công cụ chuẩn hóa | ~19.800 (phần lớn cache) | 1 | đếm đúng trên toàn bộ 7.009 bản ghi |

- **`data.propose_tool`:** agent đề xuất công cụ chuẩn hóa từ các bước đã chốt (không giữ bước thử sai), giá trị thay đổi thành tham số. Công cụ luôn ở trạng thái đề xuất; chủ sở hữu (cá nhân) hoặc admin (tenant) xem các bước rồi bật. Trang công cụ hiển thị từng bước, code giữ xuống dòng, cảnh báo khi có `data.script`.
- **`{{step:N}}`:** bước `data.query`/`data.script` trong công cụ học được đọc kết quả đầy đủ của bước trước (lưu thành result_id). Chỉ công cụ local được tham chiếu, nên kết quả untrusted không lọt vào tham số của lệnh gọi ra ngoài. Bước đã được bước sau xử lý chỉ trả result_id, không đổ dữ liệu thô vào context.
- **Script trong công cụ đã duyệt chạy không hỏi lại:** code cố định đã được người có quyền xem khi bật công cụ (công cụ tenant: admin; cá nhân: chính chủ khi tenant cho tự duyệt). Script viết trong chat vẫn luôn phải duyệt.
- **`count_logs` (Elasticsearch):** đếm và nhóm bằng aggregation trên toàn bộ bản ghi khớp; field text tự thử bản `.keyword` (cả khi Elasticsearch báo lỗi lẫn khi trả 0 nhóm). Trước đó agent đếm bằng `search_logs` size 5000 nhưng connector chỉ trả 100 bản ghi, nên số đếm sai mà không ai biết; nay `_filter` cảnh báo khi chỉ lọc trên một phần của tổng số khớp.
- **Reflector chỉ nhận 1.500 ký tự đầu kết quả của mỗi bước:** trang Đo lường cho thấy Reflector tốn ~28.000 token input mỗi lần vì nhận nguyên trace kèm kết quả thô.
- **Hết số bước không còn bỏ cả lượt:** khi chạm giới hạn (nâng từ 8 lên 12 bước), model buộc phải tổng kết những gì đã có. Trước đây lượt 15 lệnh chỉ trả "vượt số bước tối đa".

## Đợt 21 — 2026-11-11: LLM tự host trong mạng nội bộ

- **Vấn đề:** lấy danh sách model của dịch vụ tương thích OpenAI chạy trong mạng nội bộ báo "Base URL không được trỏ tới địa chỉ nội bộ". Base URL chỉ nhận https tới địa chỉ công khai, và key phải dài 20–300 ký tự, nên LLM tự host (vLLM, Ollama, LiteLLM) không dùng được.
- **Thay đổi:** form LLM có ô "Cho phép địa chỉ mạng nội bộ" (chỉ org admin, lưu cùng credential đã mã hóa). Khi bật: nhận địa chỉ nội bộ, nhận cả http nhưng chỉ khi mọi IP phân giải ra đều nội bộ, giao diện cảnh báo khi dùng http; dịch vụ tương thích OpenAI nội bộ nhận key ngắn. Địa chỉ công khai vẫn bắt buộc https; loopback, link-local (gồm metadata của cloud) luôn bị chặn.
- **Docker:** thêm `host.docker.internal` để gọi LLM chạy trên chính máy host (trong container, `localhost` là container).

## Đợt 22 — 2026-11-11: định dạng nội bộ lọt ra câu trả lời

- **Vấn đề:** thỉnh thoảng câu trả lời hiện dòng `[Lệnh kibana_staging.count_logs {...}: approved <untrusted>...]`. Đó là định dạng mà `load_history` dùng để đưa kết quả lệnh đã duyệt vào lịch sử, nhưng nó được nối thẳng vào lời của agent ở lượt trước, nên model tưởng chính mình từng viết như vậy và chép lại (thấy 2 lần, với LLM tương thích OpenAI).
- **Thay đổi:** kết quả lệnh duyệt sau nằm trong một message riêng ghi rõ "[Hệ thống] … dữ liệu tham khảo, không phải lời của bạn". Câu trả lời của model, và câu trả lời cũ khi nạp lại làm lịch sử, được lọc bỏ dòng `[Lệnh …]` và thẻ `<untrusted>`, gộp dòng trống thừa.

## Đợt 23 — 2026-11-11: "[object HTMLDivElement]" trên các trang quản trị

- **Vấn đề:** trang Biên dịch L2 hiện "[object HTMLDivElement],…" thay cho danh sách lần biên dịch. Các view gọi `main.append(...)` (API DOM gốc) với mảng phần tử, mà API này đổi mảng thành chuỗi; cùng lỗi ở trang Duyệt lệnh. Cũng vì vậy `isAdmin() && h(...)` hiện chữ "false" với người không phải admin, và trang Đo lường có thể hiện "null".
- **Thay đổi:** `h()` và vùng nội dung của mọi trang dùng chung một quy tắc thêm phần tử con: làm phẳng mảng, bỏ `null`/`undefined`/`false`. Đã duyệt qua mọi trang trên trình duyệt, không còn chuỗi lỗi nào.

## Đợt 24 — 2026-11-11: nhiều cấu hình LLM, biểu đồ token theo LLM

- **Lưu nhiều cấu hình LLM:** bảng `llm_profile` (tên, nhà cung cấp, Base URL, model; key mã hóa) và cấu hình đang dùng ở `app_setting`. Trang Cài đặt liệt kê cấu hình đã lưu với nút Dùng / Sửa / Xóa; sửa được mà để trống key để giữ key cũ, chỉ khi giữ nguyên nhà cung cấp và Base URL. Key duy nhất của phiên bản trước tự chuyển thành cấu hình "Mặc định". Xóa cấu hình đang dùng thì không tự chọn cấu hình khác.
- **Biểu đồ token theo LLM:** trang Đo lường có cột chồng theo ngày (14 ngày), mỗi "cấu hình · model" một màu cố định theo thứ tự xuất hiện lần đầu (không theo thứ hạng), quá 6 LLM gộp vào "Khác"; có chú thích, tooltip theo ngày và bảng số liệu. Palette đã chạy validator CVD/độ tương phản cho nền sáng và tối; ở nền sáng ba màu dưới 3:1 nên bảng số liệu luôn đi kèm.
- `llm_call` ghi thêm tên cấu hình; model lấy theo tier khi phản hồi stream của dịch vụ tương thích không có tên model (trước đây ghi rỗng, hiện là "(không rõ)").
- **Lỗi thấy khi xem trên trình duyệt:** CSP `default-src 'self'` chặn thuộc tính `style` viết thẳng, nên màu được gán bằng class.

## Đợt 25 — 2026-11-11: tri thức sinh quá nhiều, tổng hợp và duyệt hàng loạt

- **Vấn đề:** 122 KU ứng viên sau một buổi dùng, nhiều mục trùng ý (cùng một ý viết khác câu chữ hay khác ngôn ngữ, Curator dùng embedding băm theo từ vựng nên không nhận ra), nhiều mục nói về chính cơ chế của agent (gateway, duyệt lệnh).
- **Duyệt hàng loạt:** trang Tri thức có lọc theo loại, ô chọn từng KU, chọn tất cả, "Chấp nhận đã chọn" / "Loại đã chọn" (`POST /api/ku/review-batch`).
- **Tổng hợp trùng lặp:** job nền chia ứng viên theo loại, mỗi lô tối đa 40 KU, chạy song song 3 lô; LLM gom KU trùng ý thành nhóm kèm bản gộp và đề xuất loại KU ít giá trị. Chỉ là đề xuất: người duyệt sửa bản gộp, chấp nhận từng nhóm hoặc "Gộp và chấp nhận tất cả", loại các mục đề xuất. Bản gốc chuyển "bị loại" kèm `superseded_by` và sự kiện `MERGE`, truy vết được; bản gộp mang mức tin cậy nguồn thấp nhất trong nhóm. Không có LLM thì gom theo trùng từ vựng.
- **Lần thử đầu báo 502:** gửi cả 122 KU trong một request mất quá lâu qua relay (33 KU đã mất khoảng 60 giây). Nay chạy nền theo lô, giao diện hiện tiến độ. Trên dữ liệu thật: 5 lô, khoảng 1 phút, 72 KU gộp còn 23 và 21 KU đề xuất loại.
- **Giảm tốc độ sinh mới:** Reflector rút 0–3 KU mỗi lượt (trước là tối đa 5), không ghi điều về cơ chế của agent/gateway/duyệt lệnh, không ghi lại điều đã có trong KU đã nạp.

## Đợt 26 — 2026-11-11: giữ phiên và trạng thái các màn qua refresh

- **Phiên trượt:** cookie phiên (HttpOnly) trước đây hết hạn cố định 12 giờ sau khi đăng nhập. Nay đang dùng thì tự gia hạn (khi còn dưới nửa thời hạn, để không ghi DB mỗi request), hết hạn sau 12 giờ không hoạt động, tối đa 30 ngày kể từ lúc đăng nhập.
- **Vị trí trên URL:** `#/t/<tenant>/<màn>[/<hội thoại>]`; refresh, Back/Forward và link mở đúng tenant, màn, hội thoại.
- **Trạng thái từng màn** lưu trong localStorage theo người dùng và tenant: tin nhắn đang gõ (theo từng hội thoại), môi trường chat, bộ lọc và form thêm KU, đề xuất tổng hợp KU (đang chạy thì theo dõi tiếp, xong thì mở lại, bỏ các KU đã xử lý trong lúc đó), form kết nối và kết nối đang sửa, form cấu hình LLM và cấu hình đang sửa, overlay chính sách đang soạn. Không bao giờ lưu key, mật khẩu, secret hay kubeconfig; bản nháp xóa khi lưu thành công.
- **Lượt chat đang chạy khi refresh:** lượt vẫn chạy trên server; hội thoại trả `running`, giao diện hiện "agent vẫn đang trả lời" rồi tự hiện câu trả lời khi xong.
- Đã thử trên Chrome: refresh ở màn Tri thức (giữ bộ lọc và nháp), ở chat (giữ hội thoại, nháp tin nhắn), ở Cài đặt (giữ cấu hình đang sửa, ô key vẫn trống), và nút Back.

## Đợt 27 — 2026-11-11: biểu tượng xoay cho dòng đang thực hiện

- Helper `busy(text)`: spinner 12px ở đầu dòng kèm nội dung, `role="status"`. Dùng cho: tiến độ tổng hợp KU, công cụ đang chạy trong chat, lượt chat đang chờ sau khi tải lại trang, kiểm tra kết nối, tải danh mục công cụ và công cụ học được. Hệ thống bật giảm chuyển động thì spinner đứng yên thành chấm tròn.
- Kiểm tra kết nối mà request lỗi thì xóa spinner thay vì để quay mãi.

## Đợt 28 — 2026-11-11: đề xuất tổng hợp KU mất khi F5 hoặc chuyển màn

- **Nguyên nhân:** job chỉ nằm trong bộ nhớ server, nên mất mỗi lần server khởi động lại (kể cả khi triển khai bản mới). Ngoài ra trong lúc theo dõi, chỉ một lần hỏi tiến độ bị lỗi (server đang khởi động lại, mạng chập chờn) là giao diện xóa job đã ghi nhớ.
- **Thay đổi:** job lưu trong bảng `ku_consolidation` (danh sách lô, lô đã xong, kết quả từng lô ghi ngay khi xong). Server khởi động lại thì chạy tiếp các lô còn dở, không chạy lại lô đã xong; job quá 1 ngày thì đánh dấu lỗi. Giao diện chỉ bỏ job khi server trả 404 (đã có lần tổng hợp mới hơn); lỗi tạm thời thì hiện "mất kết nối, đang thử lại" và tiếp tục.
- Đã thử trên trình duyệt với job 27 KU: chuyển màn giữa chừng, F5 giữa chừng, khởi động lại container giữa chừng; job chạy tiếp và trang tự hiện đề xuất khi xong.

## Đợt 29 — 2026-11-11: còn ứng viên sau "Gộp và chấp nhận tất cả"

- **Vì sao còn 46 ứng viên:** đề xuất gần nhất chỉ xét loại procedure (một lần chạy thử khi sửa lỗi ở đợt 28 dùng bộ lọc này và thay thế đề xuất đầy đủ trước đó, vì mỗi tenant giữ một đề xuất), nên 42 ứng viên loại khác chưa được xét; còn 4 procedure không trùng với mục nào nên nút gộp không chạm tới. Giao diện không cho biết phạm vi của đề xuất.
- **Thay đổi:** tiêu đề đề xuất ghi phạm vi ("chỉ loại X" hoặc "mọi loại"); nút tổng hợp ghi phạm vi sẽ xét theo bộ lọc đang chọn; thêm "Chấp nhận N ứng viên không trùng"; ghi số ứng viên nằm ngoài phạm vi đề xuất và cách xét cả chúng.

## Đợt 30 — 2026-11-11: L2 không được publish, đề xuất khó duyệt

- **Vấn đề:** mọi lần biên dịch có đổi `core/rules.md` đều chờ duyệt cả gói, kèm cả playbook và hồ sơ thực thể; lịch nền tạo đề xuất mới mỗi lần học (9 đề xuất chờ duyệt dồn lại, cái sau chứa cái trước), nên từ khi có quy ước, playbook cũng không còn được publish. Đề xuất hiện dưới dạng git diff có mã KU và bộ đếm.
- **Tách phần tự publish:** playbook và hồ sơ thực thể publish ngay; chỉ khối core (nạp vào mọi lượt) và Skill chờ duyệt, theo đúng tài liệu kiến trúc.
- **Một đề xuất duy nhất:** đề xuất mới thay đề xuất cũ (cũ chuyển stale, xóa nhánh); nội dung cần duyệt không đổi thì giữ đề xuất cũ. Duyệt khi main đã đi tiếp thì áp riêng các file cần duyệt lên main hiện tại thay vì báo "đề xuất đã cũ".
- **Dễ đọc:** màn Biên dịch L2 hiện "Thêm N quy ước / Bỏ N quy ước / Giữ N" bằng lời, kèm nguồn (người dùng nói, từ kết quả công cụ, nội dung ngoài) và số lượt chat; nút "Bỏ quy ước này" cho từng quy ước (KU hết hiệu lực, đề xuất tự cập nhật); diff gốc thu gọn. Lịch sử publish thành bảng, ẩn bản stale và noop.

## Đợt 31 — 2026-11-11: tự publish quy ước core theo điều kiện

**Theo quyết định của chủ dự án (2026-11-11), khác tài liệu kiến trúc** (tài liệu yêu cầu mọi thay đổi khối core qua người duyệt). Mặc định bật "A + B", cấu hình theo tenant ở trang Chính sách (tắt / chỉ A / A + B, các ngưỡng của B).

- **Điều kiện chặn** (vi phạm thì chờ duyệt, lý do hiện trong đề xuất): nguồn là nội dung ngoài; mâu thuẫn với tri thức đang hiệu lực; trùng ý với quy ước khác đang hiệu lực; nói về cơ chế của agent/hệ thống (danh sách từ khóa); vượt ngân sách khối core; điểm golden task giảm.
- **Đường A:** nguồn là lời người dùng (khớp nguyên văn) và người nói, hoặc người thêm thủ công, là tenant_admin.
- **Đường B:** nguồn đã kiểm chứng, ≥ 3 lượt chat xác nhận, ≥ 3 lần hữu ích, 0 lần có hại, đã hiệu lực ≥ 7 ngày. Không yêu cầu nhiều người dùng khác nhau (theo yêu cầu).
- **Gỡ:** quy ước hết hiệu lực ở L1 tự được gỡ khỏi core; quy ước tự publish bị tính có hại trong 14 ngày đầu tự rút khỏi core và chờ duyệt. Chỉ bộ đếm ✓/✗ đổi thì không tạo đề xuất.
- **Giao diện:** mỗi quy ước chờ duyệt ghi "chờ duyệt vì …"; trang Biên dịch L2 có mục "Đã tự publish 14 ngày qua" với nút gỡ; quy ước bị Curator sửa nội dung hiện riêng.
- Khác đề xuất ban đầu: kiểm tra "nói về cơ chế agent" chỉ dùng từ khóa, chưa gọi LLM.

## Đợt 32 — 2026-11-11: sắp xếp lại sidebar, tra cứu L3

- **Tri thức** gộp L1, L2, L3 thành ba tab con: "Đồ thị (L3)" (mặc định), "Tri thức (L1)", "Runbook (L2)" (trước đây tên là "Tra cứu", "Đơn vị tri thức", "Biên dịch").
- **Tra cứu (L3):** ô tra cứu dùng đúng truy xuất lai của agent (vector + BM25 + đồ thị), nên kết quả là những tri thức agent sẽ nạp cho câu hỏi đó, kèm điểm; duyệt theo thực thể; đồ thị SVG (nút tri thức tô màu theo loại, nút thực thể, cạnh gộp/mâu thuẫn) với bố cục lực tự viết vì CSP không cho tải thư viện ngoài. API `GET /api/knowledge/graph`.
- **Công cụ** gộp "Kết nối công cụ" với danh mục công cụ và công cụ học được (tab con "Kết nối", "Danh mục & quyền").
- **Cài đặt** gồm tab "Chính sách" (mọi người xem, admin sửa) và "LLM" (chỉ org admin). Giữ trang Duyệt lệnh.
- Link và trạng thái cũ (`connections`, `compile`, `policy`) tự chuyển sang mục mới; tab con nằm trên URL.

## Đợt 33 — 2026-11-11: chuẩn hoá tên thực thể, đồ thị L3 kéo thả và phóng to

- `aiops/entities.py`: tên thực thể được chuẩn hoá khi thêm hoặc sửa KU và khi truy xuất. Tên viết thường, gộp khoảng trắng; bỏ `.keyword` và `*` cuối index pattern; mã HTTP viết thành `http 500`; tên lệnh được đổi thành `tool:<kết nối>.<lệnh>` kèm tên kết nối, chỉ khi tên lệnh không trùng giữa các kết nối.
- Admin gộp được nhiều tên vào một tên (`POST /api/knowledge/entities/merge`). Tên cũ thành bí danh của tenant, nên KU học sau này dùng tên cũ cũng tự đổi sang tên mới.
- Reflector nhận danh sách thực thể đang dùng để dùng lại đúng tên, tối đa 5 tên cụ thể mỗi mục.
- KU đã có được chuẩn hoá lại khi khởi động, mỗi phiên bản luật chạy một lần. Trên team-finance, số tên khác nhau giảm từ 126 xuống 94.
- Đồ thị: cuộn chuột để phóng to, kéo nền để di chuyển, kéo nút để sắp lại, nháy đúp để vừa khung. Rê chuột lên một nút thì làm mờ phần không liên quan. Khi phóng to thì hiện tên tri thức. Khung chi tiết của một thực thể gợi ý các tên gần giống để gộp.

## Đợt 34 — 2026-11-11: template Prometheus và Alertmanager

- `prometheus`: query, query_range, list_alerts, list_rules, list_targets, label_values, metric_metadata, đều R0 (chỉ đọc). Dùng được cho Mimir, Thanos, VictoriaMetrics; xác thực bằng Bearer token hoặc basic auth, có header X-Scope-OrgID cho bản đa tenant. Để tiết kiệm token, query_range trả min/max/avg/last của mỗi chuỗi kèm tối đa 30 điểm mẫu; list_targets gom theo job và chỉ liệt kê target đang down.
- `alertmanager`: list_alerts (gom theo alertname và severity, lọc bằng matcher `=`, `!=`, `=~`, `!~`), list_silences (R0); create_silence và expire_silence ở mức R3, chạy thử trước để biết sẽ chặn bao nhiêu cảnh báo hoặc sẽ gỡ silence nào.

## Đợt 35 — 2026-11-12: auto mode thay điểm tin cậy

Theo cách của auto mode trong Claude Code.
- **Ma trận:** ô có ngưỡng điểm tin cậy được thay bằng ô auto mode. Một classifier hai bước (lọc nhanh, rồi suy xét kỹ khi bị đánh dấu) xét lệnh theo luật viết bằng chữ của tenant (environment, hard_deny, soft_deny, allow).
- **Đầu vào của classifier:** chỉ lời người dùng, lệnh họ đã duyệt, và tên, tham số các lệnh agent đã gọi. Vì không đọc kết quả công cụ, nên bỏ cờ untrusted dùng làm cổng chặn, cùng `untrusted_auto` và 3 tham số grant policy theo môi trường.
- **Bị chặn:** agent nhận lý do và tìm cách khác; chặn 3 lần liên tiếp, hoặc 20 lần trong một lượt, thì hỏi người.
- **Bỏ:**
  - điểm tin cậy (skill, precedent, dry_run, independent);
  - kiểm tra "đối tượng chưa từng thấy";
  - ngưỡng độ tin trong cài đặt sự cố.
- **Thêm:**
  - `auto_rules` cho luồng sự cố: luật tự xử lý đứng ở chỗ lời người dùng;
  - chạy thử phía server lỗi thì bắt buộc hỏi.

## Đợt 36 — 2026-11-12: duyệt lại lệnh đã từ chối, thẻ duyệt và câu hỏi kiểu Claude

- **Lỗi:** người dùng từ chối lệnh rollback, kèm lý do "kiểm tra registry trước". Lượt sau, agent kiểm tra xong rồi viết "lệnh rollback đang chờ duyệt", nhưng không gọi công cụ, nên không có thẻ nào để duyệt.
  - Nguyên nhân 1: model chép mẫu câu "… đang chờ duyệt" từ lịch sử.
  - Nguyên nhân 2: từ chối không làm agent chạy tiếp.
- **Sửa:**
  - Runner nhắc agent một lần khi câu kết thúc nói có lệnh chờ duyệt mà lượt đó không có lệnh nào chờ.
  - Lịch sử ghi rõ "người dùng từ chối, ghi chú: …; khi đã làm theo mà vẫn cần thì gọi lại công cụ".
  - Từ chối kèm ghi chú thì agent tự làm tiếp; từ chối không ghi chú thì dừng, như Claude Code.
- **Thẻ duyệt:**
  - Có câu mô tả `_why` của agent.
  - Nút grant ghi rõ phạm vi.
  - Một ô ghi chú cho cả Chạy và Từ chối; ghi chú khi chạy được gửi cho agent sau kết quả. Từ chối không còn bắt buộc lý do.
- **Công cụ `ask_user`:** agent hỏi bằng nút lựa chọn, có ô "Khác".

## Đợt 37 — 2026-11-19: kho tri thức kiểu "LLM wiki"

Theo ý tưởng "LLM wiki" của Karpathy (raw / wiki / luật xử lý; ingest, query, lint), áp vào khung KU có duyệt và audit.
Số trên dữ liệu thật trước khi làm: 316 ứng viên so với 54 KU đang dùng, 94 cạnh (đều `refines`), 98/137 thực thể chỉ ở một KU,
tri thức chỉ đến từ episode.
- **Kiểm tra mỗi ngày (`lint.py`):** ứng viên chung quá 7 ngày chưa được duyệt hay nguồn thứ hai xác nhận thì chuyển `rejected`
  (op `EXPIRE`, hoàn tác được). 7 ngày vì chưa ứng viên nào được duyệt sau 4 ngày tuổi. Báo cáo ở màn Tri thức (L1): nhóm tên
  thực thể chỉ khác dấu nối/số nhiều kèm nút gộp, ứng viên mâu thuẫn với KU đang dùng, KU 30 ngày không được nạp.
  Lần đầu loại 12 ứng viên, gợi ý 3 nhóm tên.
- **Nguồn ngoài episode (`sources.py`):** tab Tri thức > Nguồn nhận markdown/txt; cắt theo tiêu đề, mỗi đoạn tối đa 6 KU, admin
  có thể chấp nhận luôn. Sự cố resolved/closed có nguyên nhân (độ tin ≥ 0,5) được đọc nguyên ca, tối đa 3 KU; đọc theo từng mục
  thì một sự cố ra 11 KU lặp ý. Nhiều đoạn của một tài liệu chỉ tính là một nguồn khi xét xác nhận độc lập. 13 sự cố cũ cho 31 KU.
- **Cạnh `related`:** Curator nối KU mới tới tối đa 3 KU, điểm = tổng IDF thực thể chung + 2×cosine, ngưỡng 6 (ngưỡng 5 kéo vào
  cặp chỉ chung "token", "log"). Lint nối bù: 489 cạnh. Golden giữ 0,9.
- **Trang thực thể:** mọi thực thể có từ 2 KU (hoặc có fact) thành một trang, dựng từ KU chứ không do LLM viết. 42 → 60 trang.
- **Agent tự tra:** `search_knowledge`, `read_knowledge_page`; KU tìm được tính vào `ku_used`. Luôn có trong danh sách công cụ.
- **Lưu từ câu trả lời:** nút "Lưu vào tri thức" trong chat. Lưu cho nhóm từ câu trả lời dựa trên nội dung ngoài thì KU mang mức
  `external_untrusted`; ký ức cá nhân có hiệu lực ngay.
- **Chưa làm:** đoạn tóm tắt do LLM viết ở đầu trang thực thể. Còn mở: khoảng 54 ứng viên mới mỗi ngày, lint chỉ chặn tồn đọng
  ở mức khoảng một tuần; muốn giảm hẳn phải giảm lượng Reflector sinh ra.

## Đợt 38 — 2026-11-19: gộp KU trùng, kể cả KU đang dùng

Trang thực thể không do LLM viết lại, nên trùng lặp phải gộp ở mức KU. Trước đợt này có hai lỗ: Curator chỉ so với `near()`
(embedding băm, bỏ sót cùng ý khác chữ: sự cố cmp-document cho 3 ADD dù đã có KU về nó), và "Tổng hợp trùng lặp" chỉ gộp ứng viên.
- **Curator thấy KU cùng chủ đề:** ngoài `near()`, nhận thêm tối đa 4 KU cùng loại chung thực thể hiếm (`topic_peers`, cùng điểm
  IDF với cạnh `related`), đánh dấu `via=entity` để Curator heuristic không coi là gần nghĩa.
- **Tìm trùng theo cụm (`dedup.py`):** cụm = KU cùng loại trên một trang thực thể, thực thể hiếm xét trước, mỗi KU một cụm,
  cụm không đổi thì không gọi lại LLM. LLM chia nhóm "cùng một điều":
  - ứng viên trùng một KU khác: tự loại (op `CONFIRM`), nguồn của nó thành xác nhận cho KU giữ lại, trừ khi nguồn kém tin hơn;
  - nhóm chỉ toàn ứng viên cần viết bản gộp: tự gộp thành một ứng viên mới (actor `dedup`), cổng duyệt xét như mọi ứng viên;
    lần chạy thật đầu tiên LLM không chọn "trùng hệt" lần nào, nên 19/22 đề xuất là nhóm chỉ toàn ứng viên phải chờ admin;
  - nhóm có KU đang dùng cần viết bản gộp, hoặc từ 2 KU đang dùng: thành đề xuất ở màn Tri thức (L1), admin sửa được bản gộp,
    bấm Gộp hoặc Bỏ qua. Nhóm đã bỏ qua không được đề xuất lại.
- **`merge` nhận KU đang dùng:** bản gộp có hiệu lực ngay, cộng dồn bộ đếm hữu ích/có hại; bản gốc đang dùng chuyển `deprecated`
  kèm `superseded_by`.
- **Chạy:** sau lần kiểm tra hằng ngày, trong luồng nền; nút "Tìm KU trùng ngay". Tối đa 60 cụm mỗi lần.
  Dữ liệu thật: 134 cụm, khoảng 700 token input mỗi cụm; thử 4 cụm ra 2 đề xuất đúng, golden giữ 0,9.

## Đợt 39 — 2026-11-22: cân nhắc Code Mode, gọi song song nhiều hơn mỗi bước

Xét đề xuất "Code Mode" (Cloudflare, Anthropic: model viết script gọi nhiều công cụ, kết quả trung gian không vào context).

- **Đo trên `tool_call_audit`** (196 lượt, 2.344 lệnh, 11–22/11): trung vị 8,5 lệnh mỗi lượt, p90 26; 47 lượt gọi một công cụ từ 10 lần.
  Nhưng lệnh lặp là điều tra: mỗi câu PromQL hay lệnh kubectl khác nhau, chọn theo kết quả bước trước, không phải vòng lặp trên danh sách biết trước.
- **Quyết định: chưa áp dụng.** Script không cắt được bước suy luận nào; lịch sử đã cache, kết quả lớn đã có `_filter`/`data.query`.
  Sandbox chạy script là hạ tầng mới và biến nhiều lệnh thành một hộp đen, phá duyệt từng lệnh và hoàn tác của gateway.
- **Xét lại khi:** có nhiều việc dạng "N mục cùng tiêu chí" (làm `agent.batch {tool, items, filter}` trước, mỗi mục vẫn qua gateway);
  một tenant vượt khoảng 150 công cụ (tool search); relay hỗ trợ programmatic tool calling của Anthropic (lệnh gọi từ script vẫn về client, giữ được gateway).
- **Chỗ hở thật:** chỉ khoảng 1,4 lệnh mỗi bước model (lệnh cùng giây coi là một bước), mỗi bước 15–20 giây; các truy vấn độc lập bị tách nhiều bước.
  `AGENT_SYSTEM` và `SUBAGENT_SYSTEM` nay yêu cầu liệt kê dữ liệu cần cho các giả thuyết rồi gọi hết lệnh không phụ thuộc nhau trong cùng một lượt,
  chỉ tách bước khi tham số phụ thuộc kết quả trước. Đo lại cùng chỉ số sau triển khai; mục tiêu 2,5–3 lệnh mỗi bước.

## Đợt 40 — 2026-11-23: học từ sự cố theo căn cứ của từng KU

Trước đợt này, 15 sự cố đã thành nguồn tri thức nhưng cho 0 KU đang dùng: 34 ứng viên, 12 bị loại. Có hai nguyên nhân. Một là cả sự cố
bị coi là `external_untrusted` khi một bước bất kỳ đọc log, OpenStack hay `data.query`. Hai là chỉ sự cố có nguyên nhân đạt độ tin ≥ 0,5
mới được học, nên 41/56 sự cố bị bỏ qua, mất cả những fact và cách điều tra đúng của chúng.
- **Bản ghi sự cố có mã căn cứ:** `[CB]` cảnh báo, `[NN]` nguyên nhân, `[NV]` việc người vận hành đã làm, `[Bn]` từng bước đã chạy (bước đọc
  từ vết điều tra và hội thoại, tối đa 24, rồi lệnh khắc phục kèm kết quả kiểm tra). Bước có cấu trúc kèm 300 ký tự kết quả. Bước chữ tự do
  không đưa nguyên văn vào, để model rút KU không đọc phải nội dung người ngoài viết. Bảng mã → mức tin lưu ở `source_doc.evidence`.
- **Mức tin theo từng KU (`evidence_trust`):** lấy mức thấp nhất trong các mã KU trích; mã không có trong bảng thì không tính, nên model
  không bịa mã để nâng mức tin được. Bước có cấu trúc: `verified_tool`; bước chữ tự do: `external_untrusted`; `[CB]`, `[NV]`: `internal_doc`;
  `[NN]`: `verified_tool` khi có lệnh khắc phục kiểm tra đạt, ngược lại `external_untrusted`. Lesson/insight dựa vào lệnh khắc phục chưa
  kiểm tra thì `external_untrusted`; lệnh kiểm tra không đạt là căn cứ cho bài học phủ định. Cổng duyệt giữ nguyên: tự nâng khi có 2 nguồn độc lập.
- **Bỏ ngưỡng 0,5 khi chọn sự cố.** Ngưỡng chuyển thành điều kiện kiểm chứng của `[NN]`. Sự cố không có nguyên nhân và không có bước nào
  vẫn được ghi một nguồn `done` (skipped), để không bị xét lại mãi và chặn hàng đợi.
- **`data.query` có `trusted_when`:** mang mức tin của kết quả gốc trong `tool_result`.
- **`trusted_view` (khoá template mới):** hàm (kết quả) → phần có cấu trúc, chỉ dùng khi dựng bản ghi sự cố; agent vẫn thấy nguyên kết quả và
  cờ chưa tin cậy ở gateway giữ nguyên, vì agent cần tên tài nguyên để làm việc. OpenStack api_read giữ trường theo danh sách cho phép, không
  theo danh sách cấm, vì khách hàng viết được nhiều trường hơn name/description (metadata, tags, user_data, hostname, khoá của addresses,
  fault.message). Kết quả lớn đọc bản đầy đủ trong `tool_result`; hết hạn 7 ngày thì bước đó vẫn chưa tin cậy. Thay cho `trusted_when` theo
  đường dẫn hạ tầng làm thử trước đó.
- **kubectl có `trusted_view`:** `describe` lọc theo dòng với danh sách khoá cho phép, bảng (Events, Conditions) tách cột theo dòng gạch và bỏ
  cột Message; `get events` dạng bảng, `-o json`, hoặc `custom-columns` chỉ gồm trường cấu trúc. Lệnh đã qua grep mất dòng tiêu đề thì
  không lọc. Trên dữ liệu thật: 39/214 bước kubectl chưa tin cậy thành căn cứ; phần còn lại chủ yếu là `logs` (48), lệnh lỗi,
  `-o yaml/jsonpath`/`custom-columns` tùy ý, và kết quả lớn đã hết hạn. Tổng căn cứ tin cậy trên 58 sự cố: 696 → 785.
- **Còn mở:** "triệt để" mới chỉ là kiểm tra đạt sau `verify_minutes`, chưa xét cảnh báo có quay lại trong N giờ không. Kết quả kiểm tra
  chưa cộng vào bộ đếm hữu ích/có hại của KU đã dùng. 15 nguồn sự cố cũ không có bảng căn cứ nên giữ mức tin cũ của cả nguồn.

## Đợt 41 — 2026-11-23: nguyên nhân gốc theo 5 Whys

"Kiểm tra đạt" (cảnh báo hết sau `verify_minutes`) không có nghĩa là đã xử lý: 2/4 sự cố kiểm tra đạt (`patch prometheus`, `uncordon`)
lặp lại 8 và 6 lần. Theo quy trình postmortem của tổ chức: hỏi "tại sao" tới khi gặp một điểm yếu sửa được của hệ thống, không dừng ở
"do người làm sai" hay tác nhân kích hoạt; `mitigated` là dịch vụ đã phục hồi nhưng nguyên nhân gốc có thể chưa sửa; S3 cùng nguyên nhân
lặp lại 2 lần trong 30 ngày là dấu hiệu chưa xử lý.
- **Báo cáo điều tra có chuỗi 5 Whys:** mỗi mắt xích trích `S<n>` (20 bước đầu của lượt điều tra, đánh mã) hoặc `CB`; không trích được
  thì là giả thuyết. Điểm dừng: `weakness` (điểm yếu sửa được) hoặc `no_evidence`, khi đó câu tại sao tiếp theo thành việc cần người
  (`incident_task.source='why'`). Thêm yếu tố góp phần: làm nặng hơn, phát hiện chậm, phục hồi lâu. Agent thường chỉ có căn cứ cho 1–2 mắt
  xích kỹ thuật; ép đủ 5 tầng thì model bịa chuỗi nghe hợp lý, nên mắt xích không có căn cứ không bao giờ được tin.
- **Lệnh sửa có `kind`:** `mitigate` (restart, xóa pod, scale, cordon/uncordon/drain, reboot/start/stop máy ảo; luật cứng thắng nhãn của
  model) hoặc `fix`. Kiểm tra sau khi chạy nay ghi cho cả lệnh người chạy trong hội thoại.
- **Mức (tính lúc đọc, `incidents/rootcause.py`):** 1 đã dập triệu chứng; 2 rõ nguyên nhân kỹ thuật (mắt xích có căn cứ và lệnh `fix` kiểm
  tra đạt, hoặc người xác nhận); 3 rõ nguyên nhân gốc (người xác nhận, chuỗi dừng ở điểm yếu, có việc phòng ngừa). Mức 3 bắt buộc có người
  vì nguyên nhân gốc là kết luận về quy trình, ngoài tầm quan sát của agent, giống trưởng nhóm duyệt postmortem.
- **Xác nhận:** thẻ Nguyên nhân có form sửa chuỗi, đánh dấu điểm yếu, nhập việc phòng ngừa (`source='prevent'`). Lượt điều tra mới thay
  chuỗi thì xác nhận cũ hết hiệu lực.
- **Lặp lại cùng nguyên nhân:** sau lượt điều tra có chuỗi, model nhanh so với sự cố cùng nhóm trong 30 ngày; cùng cảnh báo khác nguyên nhân
  không tính. Trùng thì ca cũ có `rc_recurred_by`, mức về 1, lesson/insight rút từ ca cũ cộng một lần có hại. Chế độ không model không so.
- **Học tri thức:** bản ghi sự cố thêm `[Wn]` (mắt xích kỹ thuật: mức thấp nhất của các bước trích; điểm yếu: chỉ tin ở mức 3; người viết:
  `internal_doc`) và `[Fn]`; `[NN]` tin từ mức 2; lệnh sửa của ca đã lặp lại không còn là căn cứ "đạt". Xác nhận sau khi nguồn đã đọc thì
  đọc lại đúng nguồn đó, không tạo nguồn mới, để cổng duyệt không tính hai lần một sự cố.
- **Soạn cho repo incidents (`incidents/export.py`):** nút trên trang sự cố mở bản nháp để chép: tiêu đề `[<SERVICE>] <triệu chứng> tại <vị trí>`,
  Phần A, comment nhật ký `<hành động> → <kết quả>` (bot của repo dựng nhật ký postmortem từ comment), và các mục postmortem có dữ liệu
  (3 mốc giờ UTC+7, 4 nhật ký, 5 Whys và yếu tố góp phần, 6 monitoring, 8 xử lý ngắn hạn, 9 action item, 11 sự cố cùng nguyên nhân).
  Không tự tạo issue. Ảnh hưởng khách hàng, SLA, `service::`, người phụ trách, tác nhân kích hoạt để TODO: lint của repo chặn merge khi
  còn TODO, nên người viết phải điền thay vì nhận số đoán. Severity gợi ý S4 cho dev/staging, môi trường khác để người đánh giá.
- **Đọc lại nguồn cũ:** nguồn sự cố đọc trước khi có bảng căn cứ được đọc lại một lần, cùng nguồn. Trước khi đọc lại (cả khi người xác nhận
  muộn), ứng viên chỉ đến từ nguồn đó chuyển `rejected`: để nguyên thì Curator thấy trùng ý và bỏ KU mới, mức tin không bao giờ đổi.
- **Chưa làm:** 58 sự cố cũ không có chuỗi nên ở mức 1 cho tới khi điều tra lại.

## Đợt 42 — 2026-11-23: chỉ ra thay đổi gây lỗi

Đối chiếu với tài liệu Cloud Operations (Gartner G00834503, benchmark AIOps, Cloud Monitor 2.0 của Alibaba): change record là bối cảnh
hàng đầu khi điều tra; AWS và Azure đều có "chỉ ra thay đổi gây lỗi"; cả hai demo của Alibaba kết thúc ở một bản release. Prompt điều
tra của aiops chỉ nói pod, event, metric, log nên agent hiếm khi xem đã đổi gì.
- **`data.recent_changes` (R0, local):** lệnh ghi chạy thành công qua aiops (`tool_call_audit` nối `tool_registry`, `action_class != read`)
  trong `[around - before_minutes, around + after_minutes]`, mặc định 6 giờ trước và 30 phút sau; lọc `env`, `contains`; tối đa 100 dòng.
  Lệnh lỗi và lệnh đọc không tính. Kết quả ghi rõ chỉ gồm thay đổi qua aiops.
- **Prompt điều tra:** truyền thời điểm cảnh báo đầu tiên, bắt gọi `data.recent_changes` rồi xem nguồn ngoài đang có kết nối (rollout
  history, thời điểm tạo ReplicaSet, helm history, deploy và pipeline GitLab, os-instance-actions OpenStack); thay đổi khớp thì nêu
  cái gì, lúc nào, ai và kiểm chứng; không thấy thì nói đã xem nguồn nào.
- **Chưa làm:** action log của CMP chưa có kết nối; thay đổi làm tay trên hạ tầng chỉ thấy được qua các nguồn trên.

## Đợt 43 — 2026-11-23: đo độ chính xác của điều tra, MTTR

Gartner khuyên thử AI trên dữ liệu của chính mình và theo dõi MTTR; benchmark AIOps có mục "đo AI trả lời đúng bao nhiêu" (AWS, Azure
có). aiops có xác nhận chuỗi 5 Whys nhưng chưa tổng hợp thành tỉ lệ.
- **Chấm theo lượt (`incidents/quality.py`, bảng `investigation_review`):** khoá là episode của lượt điều tra, vì lượt sau có thể đúng khi lượt
  trước sai; lượt mới thì chưa chấm. Thẻ Nguyên nhân có nút Đúng / Đúng một phần / Sai kèm ghi chú (`POST /api/incidents/{id}/review`),
  ghi sự kiện `reviewed` lên dòng sự kiện.
- **Suy từ lúc xác nhận 5 Whys:** giữ mọi mắt xích của agent là đúng, giữ một phần là đúng một phần, bỏ hết là sai (`source='confirm'`).
  Chấm tay thắng và không bị xác nhận sau đó ghi đè.
- **Số liệu (`GET /api/incidents/stats?days=30&env=`):** tỉ lệ đúng (và tính cả đúng một phần), số lượt đã chấm trên số lượt điều tra,
  MTTR (cảnh báo đầu tiên → mọi cảnh báo hết), thời gian từ lúc nhận sự cố tới nhận định đầu tiên, phân bố mức 0–3, 10 lượt bị chấm sai
  gần nhất. Dải số liệu 30 ngày hiện ở đầu danh sách sự cố.
- **Số đầu tiên (tenant devtest, 30 ngày tới 23/11):** 59 sự cố, 47 đã điều tra (68 lượt), MTTR trung vị 11,7 phút (trung bình 190 phút vì
  vài ca kéo dài nhiều ngày), có nhận định sau trung vị 4,7 phút, cả 59 ở mức 1, chưa lượt nào được chấm.

## Đợt 44 — 2026-11-23: link bằng chứng tới công cụ gốc

Biên bản MVP Cloud Operations yêu cầu "show ra các bằng chứng, link query của kibana, action log, victoria metrics"; Gartner gọi là
contextual linking. Trước đây bằng chứng chỉ là kết quả lưu trong aiops, người muốn tự xem phải gõ lại truy vấn.
- **`aiops/links.py`:** từ (công cụ, tham số đã chạy, giờ bắt đầu lượt) dựng link: Prometheus `/graph?g0.expr=…` (khoảng = `minutes` + 10
  phút sau mốc, hoặc `time` của truy vấn tức thời), Grafana Explore (`left` gồm datasource và PromQL, khoảng theo `range_minutes`),
  Kibana Discover (`_g` thời gian, `_a` query Lucene, mã hoá rison). Bước không có giờ riêng nên mốc là lúc bắt đầu lượt điều tra.
- **`ui_url` của kết nối** (Prometheus, Grafana, Elasticsearch): địa chỉ trình duyệt khi url là địa chỉ nội bộ; chỉ nhận http/https.
  Elasticsearch chỉ có link khi địa chỉ là Kibana.
- **Trang sự cố:** mục "lệnh đọc và bằng chứng" liệt kê các bước mở được trên công cụ gốc; mắt xích 5 Whys có link của các bước nó trích.
- **Trên dữ liệu thật:** 476/532 bước Prometheus của các lượt điều tra có link (phần còn lại là list_alerts, list_targets…); 40 bước
  Elasticsearch chưa có vì kết nối trỏ vào Elasticsearch, cần điền `ui_url`. Action log của CMP chưa có kết nối nên chưa có link.

## Đợt 45 — 2026-11-23: thông báo qua webhook

Thẻ duyệt của sự cố hết hạn vì không ai xem (việc 8 của kế hoạch sự cố); Gartner xếp Notification & Collaboration vào Incident Management.
Đã chốt dùng webhook chung thay vì gắn vào một dịch vụ cụ thể.
- **`incidents/notify.py`:** vòng nền quét ba loại việc chưa báo: sự cố mới (`new`), lệnh của sự cố chờ duyệt (`approval:<id>`), sự cố cần
  người (`needs_human:<lượt điều tra>:<lần lặp>`, nên lượt mới hay lần lặp mới thì báo lại). Quét thay vì móc vào từng chỗ đổi trạng thái
  để không sót ca nào, kể cả sau khi khởi động lại. Bảng `incident_notice` giữ khóa đã báo; ghi khóa trước rồi mới gửi ở luồng nền,
  lỗi thì ghi `failed` và không thử lại; tối đa 10 tin mỗi tenant mỗi vòng. Chạy cả khi luồng cảnh báo tắt, vì lệnh đã xin duyệt vẫn cần người xem.
- **Bật lần đầu không xả lịch sử:** lúc bật, việc đang có sẵn được ghi `skipped`; không dựa vào so mốc giờ vì giờ chỉ chính xác tới giây.
- **Thân tin:** JSON có `text` (Slack, Mattermost và webhook vào của ứng dụng chat nhận thẳng), kèm `event`, `incident` (id, tiêu đề, môi
  trường, mức, link `#/t/<tenant>/incidents/<id>`) và `action` (công cụ, lệnh, giờ hết hạn duyệt). Không gửi log hay kết quả điều tra.
- **Cài đặt (Cài đặt → Cảnh báo, tenant admin; `GET/PUT /api/notify-settings`, `POST /api/notify-settings/test`):** cả khối mã hóa trong
  cột `tenant.notify` vì URL webhook thường chứa token; API chỉ trả scheme và máy chủ. Địa chỉ mạng nội bộ cần org admin bật, như kết nối.
  Địa chỉ aiops trong link mặc định là địa chỉ đang mở trang lúc lưu.
- **Chưa làm:** chưa thử với webhook thật của netchat; nút duyệt ngay trong tin chat (cần bot trung gian gọi lại API aiops).

## Đợt 46 — 2026-11-24: mức S1–S4 theo ảnh hưởng, điều kiện postmortem

Severity trước đây lấy thẳng từ nhãn cảnh báo; bản nháp export để TODO ở môi trường thật. Quy trình repo incidents chấm mức theo ảnh hưởng
khách hàng (S1 nhiều khách hàng hoặc mất dữ liệu, S2 vài khách hàng hoặc một tính năng, S3 chưa ảnh hưởng nhưng mất dự phòng, S4 chỉ nội
bộ; lỗi control plane là ảnh hưởng khách hàng; mất dữ liệu luôn S1; chưa chắc chọn mức cao hơn). Gartner gọi là Prioritization Scoring.
- **`incidents/impact.py`:** người trả lời trên trang sự cố (khách hàng bị ảnh hưởng: chưa biết / nội bộ / chưa ảnh hưởng / vài / nhiều;
  mất dữ liệu; control plane; mất dự phòng; cảnh báo không phát hiện; suýt thành sự cố lớn; lan sang service khác), lưu ở `incident.impact`;
  mức và điều kiện postmortem tính lúc đọc. Chưa có người trả lời thì chỉ là gợi ý (dev/staging S4; môi trường thật: critical S2, còn lại
  S3), hiện là `S2?`. Dùng form thay vì `ask_user` của agent vì đây là điều agent không quan sát được.
- **Postmortem bắt buộc khi:** S1/S2, cảnh báo không phát hiện, suýt thành sự cố lớn, lan sang service khác, hoặc S3 lặp lại ≥ 2 lần trong
  30 ngày (ca này + số lần mở lại/gộp + sự cố cùng nhóm). Hạn 5 ngày làm việc từ lúc phục hồi.
- **Nơi dùng:** badge S1–S4 ở danh sách và đầu trang sự cố (badge mức cảnh báo vẫn giữ), thẻ "Mức độ", sự kiện `impact_assessed`, bản
  nháp export (severity, "Ảnh hưởng khách hàng", "Cần postmortem. Lý do"), thông báo webhook.
- **Chưa làm (khoảng trống):** chưa có mapping khách hàng ↔ project (module CRM trên CMP trong biên bản họp), nên chưa tự điền được số
  khách hàng bị ảnh hưởng; có mapping thì gợi ý theo project của tài nguyên trong cảnh báo thay vì theo mức cảnh báo.

## Đợt 47 — 2026-11-24: topology nhiều tầng, giai đoạn A

Theo `TOPOLOGY-PLAN.md` (đã chốt: topology là dữ kiện có thời hạn, mức tin theo cạnh; tên kiểu và khoá là tạm, đổi theo data model chung).
- **`aiops/topology.py`, bảng `topo_entity`, `topo_edge`, `topo_scan`:** quét k8s (cluster, node, PV, PVC) và OpenStack (máy ảo, volume,
  project; hypervisor và backend lưu trữ khi tài khoản có quyền admin, không có thì ghi tầng bị bỏ qua) bằng công cụ đọc đang bật của kết
  nối dùng chung, tài khoản bot, audit `decision='system'`. Gọi connector trực tiếp như lúc lấy cảnh báo, không qua classifier.
- **Cạnh có thời hạn:** đổi thì đóng cạnh cũ (`valid_to`) và mở cạnh mới; thực thể không còn trong danh sách đầy đủ thì `gone_at` và đóng
  cạnh. Danh sách bị cắt (kubectl cắt đầu ra, quá 20 trang Nova/Cinder) thì không đánh dấu gì biến mất.
- **Cách nối:** node → máy ảo theo `providerID`, PV → volume theo `volumeHandle` của Cinder CSI: tham chiếu thẳng nên `how='api'`; node
  không có `providerID` thì nối theo IP nội bộ trùng (`match`, luôn là gợi ý).
- **Mức tin (`trust`):** cạnh tin cậy tại t khi khoảng hiệu lực bao trùm t và lần thấy gần nhất cách t không quá ngưỡng theo loại cạnh
  (`TRUST_HOURS`, đề xuất chờ người vận hành xác nhận); còn lại là gợi ý kèm lệnh đọc trực tiếp trong `verify`.
- **Công cụ `data.topology` (R0, local):** từ nhãn cảnh báo (`node`, `instance`, `persistentvolumeclaim`+`namespace`; `pod` thì trả lệnh
  `get pod -o wide`) đi xuống các tầng dưới tại `at`, kèm thực thể dùng chung host/backend/máy ảo và tầng bị bỏ qua. Tên do người đặt
  (máy ảo, volume) không khớp mẫu an toàn thì thay bằng id, để chữ tự do không vào context. Ánh xạ cảnh báo → thực thể tính lúc đọc,
  không lưu bảng `alert_entity` như bản phác.
- **`data.recent_changes`** có thêm `topology_changes` (cạnh đổi trong khoảng, không tính lần đầu thấy). Prompt điều tra gọi `data.topology` trước.
- **Lịch quét:** 6 giờ một lần; sự cố mở không sớm hơn lần quét gần nhất mà lần đó đã cách hơn 15 phút thì quét lại một lần. Cài đặt → Cảnh
  báo có thẻ Topology (nguồn, tầng bị bỏ qua, số thực thể, Quét ngay).
- **Quét thử trên bản sao DB (tenant devtest):** 696 máy ảo, 4266 volume, 6 hypervisor, 9 backend, 7 node (cả 7 nối máy ảo bằng
  `providerID`), 21 PV; quét lại 25 giây. Lần đầu chỉ đọc được 1000 volume vì Cinder phân trang, đã thêm marker.
- **Chưa làm (giai đoạn B):** gom cảnh báo theo tổ tiên chung, khoanh vùng ảnh hưởng trên thẻ Mức độ, màn đồ thị topology.

## Đợt 48 — 2026-11-24: đồ thị topology trên trang sự cố (giai đoạn B1)

- **`topology.incident_view` (`GET /api/incidents/{id}/topology`):** thực thể của cảnh báo tại lúc cảnh báo bắt đầu và chuỗi tầng dưới; cluster
  của node; thứ khác cùng dùng các thực thể đang vẽ gộp thành nhóm có đếm ("+18 máy ảo khác"); thực thể đang có cảnh báo ở sự cố khác mà
  tầng dưới gặp phần đang vẽ thì vẽ cả đoạn nối. Tính lúc đọc; trang tải một lần, nút Làm mới tải lại.
- **Nghi gây lỗi:** (1) thực thể mà mắt xích 5 Whys có căn cứ đọc tới (`step_entities`: `api_read /servers|volumes/<id>`, `get|describe
  node|pv|pvc|pod`), sâu nhất trước; (2) tầng dưới chung của từ 2 thực thể bị cảnh báo, chỉ khi đặc hiệu: chính nó đang có cảnh báo, hoặc
  trong số thực thể cùng loại với thực thể bị cảnh báo mà phụ thuộc vào nó, từ một nửa trở lên đang bị cảnh báo. Đếm theo cùng loại chứ
  không theo "thứ trực tiếp dùng nó": nếu không, máy ảo dưới một node lỗi luôn đặc hiệu vì chỉ có một node dùng nó.
- **Pod:** lần quét đọc thêm pod của namespace có cảnh báo đang bắn của sự cố đang mở (tối đa 10 namespace); pod bị xoá thì đánh dấu mất
  theo từng namespace. Cạnh pod → node chỉ tin trong 15 phút sau lần thấy.
- **Sửa:** đánh dấu thực thể biến mất theo tập đã thấy trong lần quét, không theo `last_seen < now` (hai lần quét cùng một giây thì sót).
- **Giao diện:** SVG theo tầng (cluster → pod → node, PVC → máy ảo, PV → volume → host, backend), xếp nút để ít cạnh chéo; nghi gây lỗi viền
  đỏ đậm, bị cảnh báo nền vàng, cảnh báo ở sự cố khác viền vàng đứt, tầng dưới chung không đặc hiệu viền xanh đứt, nhóm gộp nền nhạt; cạnh
  gợi ý nét đứt. Bấm nút làm nổi tổ tiên và con cháu, không lọc. Ghi rõ cảnh báo không gắn được và tầng bị bỏ qua.
- **Trên bản sao DB:** 59 đồ thị dựng trong 0,1 giây, nhiều nhất 44 nút (trung vị 9); khi quét pod, 40/59 sự cố gắn được thực thể (trước
  là 32; phần lớn còn lại là sự cố cũ có pod đã tạo lại tên khác). Chưa sự cố cũ nào có thực thể nghi gây lỗi: chỉ 1 sự cố có 5 Whys, và
  các tầng dưới chung (backend, host) đều không đặc hiệu.
- **Chưa kiểm:** chưa xem trên trình duyệt (extension Chrome chưa kết nối).

## Đợt 49 — 2026-11-24: khoanh vùng ảnh hưởng trên thẻ Mức độ (giai đoạn B2)

- Thẻ Mức độ hiện "Khoanh vùng theo topology (gợi ý)" khi đồ thị có thực thể nghi gây lỗi: từ thực thể đó đi ngược lên tối đa 5 tầng tại lúc
  cảnh báo bắt đầu (`topology.blast`), đếm pod, node, PVC, máy ảo, PV, volume và số project của các máy ảo. Chỉ là gợi ý để người ước lượng
  ảnh hưởng khi đánh giá S1–S4, không tự đổi mức; không có thực thể nghi gây lỗi thì không hiện.

## Đợt 50 — 2026-11-24: gom cảnh báo theo tầng dưới chung (giai đoạn B3)

- **`topology.infra_match`:** cảnh báo mới và cảnh báo của một sự cố trỏ về cùng thực thể, hoặc cùng tầng dưới đặc hiệu (cùng điều kiện với
  đồ thị B1: tầng dưới dùng chung bởi nhiều thực thể cùng loại thì không tính). Trả kèm cờ mọi cạnh trên đường nối có tin cậy không.
- **Nơi dùng (`incidents/grouping.py`, cách gộp `infra` "tầng dưới chung"):** `assign` sau luật nhãn và quan hệ k8s, trước AI; `auto_merge`
  cho sự cố đang mở; cả hai chỉ khi mọi cạnh tin cậy tại lúc cảnh báo bắn. Có cạnh gợi ý thì chỉ hiện ở `suggestions` (gợi ý gộp trên danh
  sách) với ghi chú "cần kiểm chứng". Kết quả đi xuống của từng cảnh báo được nhớ trong một lần gọi vì hai hàm sau chạy mỗi 15 giây.
- **Sửa:** `start_points` lọc nhãn của exporter (kube-state-metrics) như luật k8s; trước đó cảnh báo KSM gắn vào node chạy KSM.
- **Trên bản sao DB:** 77 cặp sự cố mở chồng thời gian, luật cũ gộp được 12; luật mới không gộp thêm cặp nào, vì không host hay backend
  nào đủ đặc hiệu. Luật thận trọng như mong muốn; giá trị thật sẽ thấy khi có sự cố trên một host hay volume dùng riêng.

## Đợt 51 — 2026-11-24: điều kiện nghi gây lỗi theo tầng dưới chung

- **Ngưỡng:** `SPECIFIC_SHARE` 0,5 → 0,8, vẫn cần từ 2 thực thể cùng loại đang bị cảnh báo. Dùng chung cho đồ thị sự cố và gom cảnh báo (B3).
- **Đếm cả sự cố khác:** số đang bị cảnh báo tính cả thực thể của sự cố khác đang mở. Trước đó hai sự cố chưa gộp của cùng một host lỗi
  mỗi bên chỉ thấy một nửa nên không bên nào qua ngưỡng. Vì vậy tầng dưới chỉ một thực thể của sự cố này đi tới cũng được xét.
- **Cạnh gợi ý:** nghi theo tầng dưới chung mà đường nối có cạnh gợi ý thì lý do ghi "có cạnh gợi ý, cần kiểm chứng" và `suspect.trusted`
  là false; gom cảnh báo tự động vẫn chỉ khi mọi cạnh tin cậy.

## Đợt 52 — 2026-11-27: chat luôn có mặt, các màn mở bên cạnh

Tham khảo web app của AWS DevOps Agent. Nguyên tắc: người dùng không phải rời khung chat.

- **Khung trang:** thanh bên thu thành dải biểu tượng, nhớ lựa chọn. Mục chính (Sự cố, Duyệt lệnh, Tri thức, Công cụ) lên đầu,
  quản trị gom phía dưới. Mở một màn thì chat thu thành cột trái, màn đó mở ở khung bên phải với nút ✕. Thanh bên khi đó mở đè lên, không xô khung.
- **Kéo đổi độ rộng chat:** kéo thanh ngăn giữa chat và khung phải (300px tới khi khung phải còn 420px), hoặc dùng phím ←/→ khi thanh ngăn
  đang được chọn (Shift để bước lớn). Nhấp đúp để về 400px. Độ rộng được nhớ theo người dùng và tenant.
- **Hiệu ứng chuyển cảnh:** mở/đóng màn, thu chat, mở thanh bên đổi bố cục qua View Transitions. Các khung trượt và đổi cỡ tới chỗ mới,
  khung phải trượt vào từ bên phải. Nội dung màn mới, tab sự cố vừa bấm, tin vừa gửi và thông báo hiện dần. Mục `<details>` mở/đóng trượt theo chiều cao.
  Màu nền khi rê chuột chuyển dần. Tắt hết khi hệ điều hành bật giảm chuyển động. Trình duyệt không hỗ trợ thì đổi ngay như cũ.
- **"Mở hội thoại điều tra" rõ hơn:** hội thoại cũ lùi sang trái, hội thoại điều tra trượt vào cột chat từ phía khung sự cố, rồi cột chat chớp viền
  màu nhấn khoảng 1 giây. Áp dụng cho mọi lần đổi hội thoại khi đang mở một màn.
- **Liền mạch:** đổi màn không dựng lại chat, nên lượt đang chạy, thẻ duyệt và chữ đang gõ vẫn còn. "Mở hội thoại điều tra" đổi hội thoại ở cột chat
  và giữ nguyên trang sự cố. Mở một màn không tự đổi hội thoại.
- **Chat biết màn đang mở:** mỗi lượt gửi kèm màn đang xem, server thêm một dòng vào `<context>` của lượt.
  System prompt không đổi nên prompt cache giữ nguyên.
- **Trang sự cố:** chia 3 tab Diễn biến / Nguyên nhân / Xử lý. Tab Nguyên nhân không còn nằm ở cột phụ hẹp. Mặc định mở tab Xử lý
  khi có việc đang chờ, tab Nguyên nhân khi đã có nguyên nhân. Ở tab khác vẫn có nút "N việc đang chờ".
- **Tóm tắt sự cố chỉ ở trang sự cố:** thẻ tóm tắt nằm trên thanh tab nên tab nào cũng thấy. Hội thoại điều tra không còn thẻ tóm tắt ở cuối,
  vì trang sự cố mở ngay cạnh chat.
- Đổi tên hiển thị "Knowledge Agent" → "aiops" trên giao diện.

## Đợt 53 — 2026-11-30: giao diện tri thức (`KNOWLEDGE-UI-PLAN.md`)

- **Nhãn thống nhất:** loại KU, nguồn và thao tác trong lịch sử hiện bằng tiếng Việt ở mọi chỗ (danh sách, đồ thị, đề xuất gộp, runbook,
  nguồn, ký ức cá nhân). Badge loại dùng cùng màu với đồ thị. KU từ nội dung ngoài được tô cảnh báo.
- **Một kiểu thẻ gộp:** đề xuất gộp của vòng tìm KU trùng và kết quả "Tổng hợp trùng lặp" dùng cùng một thẻ. Danh sách KU gốc trong kết quả
  tổng hợp giờ có cả nội dung và nguồn, không chỉ tiêu đề.
- **Thêm tri thức dễ hơn:** nút "+ Thêm tri thức" (phím `n`) ở mọi tab của mục Tri thức, "+ Thêm tri thức về {thực thể}" trên đồ thị, và
  "Lưu vào tri thức" trong chat dùng chung một form. Mỗi loại KU có lời giải thích và ví dụ. Form có ô "Áp dụng khi" và chip thực thể với gợi ý
  từ thực thể đã có. Trong lúc gõ, form hiện tri thức gần giống và đánh dấu "có thể trùng". Admin chọn được "Chấp nhận luôn".
  Chế độ "Viết tự do, để AI tách" gửi đoạn ghi chú qua đường tài liệu rồi hiện các KU tách được ngay dưới form.
- **Tab tri thức gọn hơn:** mục Tri thức mở vào `Đồ thị`, rồi `Runbook` · `Tri thức (n)` · `Nguồn` · `Bảo trì` (chỉ admin). Tab Tri thức
  gộp duyệt và tra: chip trạng thái (Ứng viên kèm số), ô tìm, sắp xếp, mỗi KU một dòng mới nhất trước, bấm hoặc Enter để mở nội dung,
  nguồn và lịch sử ngay dưới dòng, Chấp nhận/Loại ngay trên dòng, phím `j`/`k`/`a`/`x`, "Tải thêm". Mâu thuẫn và đề xuất gộp thu vào dải
  "Cần quyết định" đóng sẵn, không còn đẩy ứng viên xuống dưới. Bảo trì có "Chạy học ngay", kiểm tra kho, tìm KU trùng.
- **Đồ thị kiểu Obsidian, "hành tinh và vệ tinh":** thực thể là quả cầu sáng có quầng (to và đậm theo số KU; thực thể từ 5 KU mang một sắc
  lạnh riêng cố định theo tên, thực thể nhỏ màu bạc, công cụ có vòng quỹ đạo nét đứt), KU là vệ tinh chấm nhỏ theo màu loại (ứng viên
  vòng rỗng); cạnh tới thực thể mờ như quỹ đạo, cạnh giữa các KU rõ hơn; nền sao mờ ở giao diện tối; cạnh mảnh mờ, tên nằm dưới nút và hiện
  dần khi phóng to (thực thể từ 6 KU luôn hiện); rê chuột thì cạnh và nút nối liền đổi màu nhấn, phần còn lại mờ đi; kéo một nút thì mô
  phỏng lực chạy lại, các nút nối với nó đi theo rồi lắng xuống. Zoom ngữ nghĩa: vị trí giãn theo zoom, nút to theo căn bậc hai, chữ giữ
  cỡ trên màn hình; tên đè tên khác thì ẩn. Bấm nút vẫn mở chi tiết nổi. Danh sách dưới đồ thị là dòng gọn mới nhất trước. Lăn chuột trên đồ thị để phóng to/thu nhỏ quanh con trỏ (trang không cuộn). Dàn lực mới: lực đẩy giảm theo 1/d², cạnh tới thực thể dài theo số KU nối
  vào, bước tách nút chồng nhau (đo trên 106 nút: 0 cặp chồng, đồ thị ~750 đơn vị thay vì ~3000 nên vừa khung không còn thu nút tí hon).
  Khung chưa tới 1080px thì chi tiết nổi ở góc phải đồ thị (có nút đóng), chỉ xuống dưới khi khung dưới 560px.
- **Runbook dạng cây thư mục:** như GitHub, lọc theo tên file, nội dung hiện dạng định dạng (có nút xem thô); lịch sử publish và golden
  task gập lại.
- **Nút và khoảng cách:** nút có trạng thái hover, chữ đậm vừa; nút đứng sau ô nhập, tiêu đề mục sau hàng nút có khoảng cách; link ngoài
  khung chat dùng màu accent (trước đây xanh mặc định, khó đọc ở giao diện tối).

## Đợt 54 — 2026-11-30: quản lý tenant, tài khoản và thành viên

- **Thành viên tenant** (Cài đặt → Thành viên): tenant admin thêm tài khoản có sẵn, bật/tắt vai trò bằng chip (chỉ xem, member, tenant admin,
  approver dev/staging/prod; bật "chỉ xem" thì tắt member và tenant admin), gỡ thành viên. Người khác chỉ xem danh sách.
- **Tenant** (Cài đặt → Tenant, org admin): tạo, đổi tên, lưu trữ, khôi phục. Lưu trữ thay cho xóa: ẩn với mọi người, dừng việc nền, giữ
  dữ liệu. Không lưu trữ được tenant cuối cùng còn hoạt động.
- **Tài khoản** (Tài khoản → Mọi tài khoản, org admin): tạo tài khoản (thêm luôn vào một tenant với vai trò chọn sẵn), sửa tên và quyền org
  admin, đặt lại mật khẩu (đăng xuất mọi phiên), vô hiệu hóa, bật lại. Mật khẩu sinh tự động hiện một lần kèm nút Chép. Vô hiệu hóa thay
  cho xóa để audit vẫn hiện tên. Không tự vô hiệu hóa hay tự bỏ quyền org admin của mình, không vô hiệu hóa org admin cuối cùng.
- Nút nguy hiểm (gỡ, lưu trữ, vô hiệu hóa, đặt lại mật khẩu) phải bấm hai lần thay cho hộp confirm của trình duyệt.

## Đợt 55 — 2026-11-30: chuyển giao diện sáng/tối

- **Nút giao diện** là icon nhỏ ở hàng tên người dùng, cạnh Đăng xuất. Bấm để xoay vòng Theo hệ thống → Sáng → Tối. Lựa chọn lưu trong trình duyệt,
  không gắn tài khoản, nên trang đăng nhập cũng theo. Các tab khác đổi theo ngay. `theme.js` nạp trong `<head>` và đặt `data-theme` trước
  lần vẽ đầu, nên trang không nháy màu (CSP chặn script inline). Bảng màu tối chuyển từ `@media (prefers-color-scheme)` sang
  `:root[data-theme="dark"]`. Có thêm `color-scheme`, nên thanh cuộn và ô nhập gốc cũng đổi màu theo.

## Đợt 56 — 2026-11-30: topology tầng ứng dụng (`TOPOLOGY-PLAN.md` giai đoạn E)

- **Service graph từ trace:** Tempo trên devtest sinh metric `traces_service_graph_*` vào Prometheus (repo chart CMP, MR !816). aiops đọc
  qua kết nối Prometheus: service gọi service (`cmp-api → cmp-worker` qua Celery), service gọi DB, cache (nút ảo nối xuống Service k8s theo DNS).
- **Tầng Route, Ứng dụng, Service k8s, workload** trên đồ thị sự cố, trên tầng Pod. Pod nay quét cả cụm. Workload suy từ ownerRef của pod,
  Service nối workload qua EndpointSlice, HTTPRoute nối Service. Thực thể ứng dụng phụ thuộc vào phần đang vẽ hiện với vai trò `impact`.
- **Khoanh vùng ảnh hưởng** (thẻ Mức độ) đi tới workload, route và service ứng dụng. Ví dụ một worker devtest: 40 pod, 35 workload, 19 route, 3 service.
- Cảnh báo có nhãn `deployment`/`statefulset`/`daemonset` gắn được vào workload. Bước điều tra `describe deploy …` nối được vào 5 Whys.
- **Đồ thị tri thức kiểu ngôi sao và hành tinh** (thay kiểu hành tinh và vệ tinh). Thực thể là sao: lõi trắng nhỏ không có mép, quầng loang
  to và sáng theo số KU. Quầng nền đủ đậm để sao bạc (dưới 5 KU) vẫn nổi hơn KU. Bốn tia ngắn, mảnh, lấp lánh lệch nhịp nhau; rê chuột thì
  sao đứng yên, và hiệu ứng tắt khi bật giảm chuyển động. KU là hành tinh: nhỏ hơn và nhạt hơn trước, tô khối theo màu loại; ứng viên vẫn
  là vòng rỗng. Ở giao diện sáng, lõi và tia tô đặc theo sắc. Màu gradient của KU đặt qua `element.style`, vì CSP chặn thuộc tính `style`
  viết bằng `setAttribute` (nếu đặt kiểu đó, KU thành chấm đen).
- **Đồ thị tri thức ở giao diện sáng kiểu trời chạng vạng:** nền khung chuyển sắc xanh nhạt → lavender → hồng nhạt, đủ tối để quầng trắng
  còn phát sáng (nền xám hay trắng làm quầng mất). Lõi sao là chấm trắng đặc. Quầng riêng cho nền sáng chỉ trắng sát lõi rồi tắt nhanh. Tia
  dài hơn ở giao diện tối, có viền ánh sắc mảnh nên đuôi lấp lánh vẫn thấy được; nền sao hiện mờ. Đã thử và bỏ: tô đặc sao theo sắc (trông
  phẳng), nền xám #dde2e9 (quầng chìm).

## Đợt 57 — 2026-12-01: nút sáng/tối hai trạng thái, phiên giữ lâu hơn

- **Nút giao diện chỉ còn Sáng và Tối:** icon là giao diện sẽ chuyển sang (mặt trăng khi đang sáng, mặt trời khi đang tối). Chưa bấm lần nào
  thì theo giao diện hệ thống, kể cả khi hệ thống đổi lúc đang mở. Bấm rồi thì lựa chọn lưu trong trình duyệt.
  Khi thanh bên thu thành dải biểu tượng, nút nằm ở cuối dải, dưới nhóm Quản trị.
- **Phiên đăng nhập giữ 7 ngày không hoạt động** (trước 12 giờ), vẫn tối đa 30 ngày kể từ lúc đăng nhập. Mở lại trình duyệt hôm sau không
  phải đăng nhập lại.
- **Thu gọn/mở rộng thanh bên co giãn ngang thành cột:** bề rộng thật của thanh bên chuyển động từ bản đủ nhãn về dải biểu tượng
  (và ngược lại), khung chat giãn theo từng khung hình. Trước đây dùng View Transitions hòa hoặc cắt ảnh chụp nên trông như co về góc
  trên bên trái. Khi thu, nhãn và danh sách hội thoại mờ đi trong lúc cột hẹp lại. Esc và bấm nền mờ cũng dùng hiệu ứng này.
- **Hướng dẫn sử dụng cho đội mới (`docs/USER-GUIDE.md`):** đi từ lúc org admin mở tenant, tenant admin dựng thành viên, kết nối,
  chính sách, cảnh báo, tri thức, tới chat, duyệt lệnh, sự cố hằng ngày, và nêu rõ phần nào riêng từng tenant, phần nào dùng chung
  toàn tổ chức. Ảnh chụp từ `scripts/demo_server.py`: aiops chạy trên hạ tầng giả của `tests/fakes.py` với tenant mẫu team-paas, LLM
  heuristic kèm câu trả lời viết sẵn, không có dữ liệu thật. `scripts/user_guide_shots.mjs` chụp lại toàn bộ bằng Chrome headless.
