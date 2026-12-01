# Hướng dẫn sử dụng aiops cho một đội mới

Tài liệu này dành cho một đội (ví dụ team-paas, team-iaas) muốn dùng aiops trên **tenant riêng của mình**: kết nối, tri thức,
chính sách, cảnh báo và người duyệt lệnh đều của đội, không dùng chung gì với tenant của đội khác. Ảnh chụp lấy từ bản demo trên
hạ tầng giả (`scripts/demo_server.py`), với tenant `team-paas` có ba người: `paas-lead` (tenant admin), `paas-dev` (member),
`paas-oncall` (approver prod).

- [1. Ai làm gì](#1-ai-làm-gì)
- [2. Org admin: mở tenant cho đội](#2-org-admin-mở-tenant-cho-đội)
- [3. Tenant admin: dựng tenant của đội](#3-tenant-admin-dựng-tenant-của-đội)
- [4. Dùng hằng ngày](#4-dùng-hằng-ngày)
- [5. Tách biệt giữa các đội](#5-tách-biệt-giữa-các-đội)
- [Chụp lại ảnh](#chụp-lại-ảnh)

## 1. Ai làm gì

| Vai trò | Thuộc | Làm được |
|---|---|---|
| **Org admin** | cả tổ chức | Tạo tenant và tài khoản, cấu hình LLM, proxy, quota của từng tenant, cho phép kết nối vào mạng nội bộ |
| **Tenant admin** | một tenant | Thêm thành viên và đặt vai trò, tạo kết nối dùng chung, đặt chính sách, bật luồng cảnh báo, duyệt tri thức |
| **Member** | một tenant | Chat với agent, dùng công cụ được phép, tạo kết nối cá nhân, xem sự cố và tri thức |
| **Approver dev / staging / prod** | một tenant | Duyệt lệnh cần người ở đúng môi trường đó |
| **Chỉ xem** | một tenant | Xem, không chạy lệnh |

Một người có thể có nhiều vai trò trong một tenant và thuộc nhiều tenant. Trong tenant của mình, đội tự làm mọi việc ở bảng trên
trừ dòng org admin. Xem phần 5 về những việc vẫn cần org admin.

## 2. Org admin: mở tenant cho đội

### Tạo tenant

**Cài đặt → Tenant**, nhập tên (ví dụ `team-paas`) rồi bấm **Tạo**. Tenant mới dùng chính sách gốc, chưa có kết nối nào ngoài công cụ
xử lý dữ liệu nội bộ, và chưa có thành viên. Bảng phía trên cho biết số thành viên và tenant admin của từng tenant; tenant chưa có
admin hiện chữ *chưa có*.

![Danh sách tenant và ô tạo tenant](images/user-guide/02-tenant.png)

### Tạo tài khoản và chỉ định tenant admin

**Tài khoản → Mọi tài khoản**: tạo tài khoản cho người của đội. Để trống mật khẩu thì aiops sinh mật khẩu và hiện **một lần**; gửi
cho người đó qua kênh riêng. Thêm ít nhất một người vào tenant mới với vai trò **tenant admin**. Từ đó, người này tự thêm các
thành viên khác (phần 3).

![Danh sách tài khoản và tenant của từng người](images/user-guide/03-tai-khoan.png)

### LLM, quota, proxy

- **Cài đặt → LLM**: chọn nhà cung cấp và nhập key. Cấu hình này dùng chung cho mọi tenant. Chưa có key thì agent chạy chế độ
  heuristic (lập kế hoạch theo từ khóa, không gọi model), như huy hiệu *Model: Heuristic* trong các ảnh.
- **Cài đặt → Quota**: đặt hạn mức token quy đổi mỗi ngày cho tenant mới. Hết quota thì lượt chat dừng ở *Chờ quota* cho tới khi
  được cấp thêm.
- **Cài đặt → Proxy**: khai file PAC nếu kết nối của đội phải đi qua proxy.

![Cấu hình LLM của tổ chức](images/user-guide/04-llm.png)

## 3. Tenant admin: dựng tenant của đội

Đăng nhập, rồi chọn tenant của đội ở ô chọn trên cùng thanh bên. Mỗi màn mở ở khung bên phải, khung chat luôn nằm bên trái.

![Màn đăng nhập](images/user-guide/01-dang-nhap.png)

### 3.1 Thành viên và vai trò

**Cài đặt → Thành viên**: bấm vào vai trò để bật hoặc tắt, có hiệu lực từ lượt gọi tiếp theo của người đó. Ô **Thêm thành viên**
chỉ chọn được tài khoản đã có; tài khoản mới phải nhờ org admin tạo. Nên có ít nhất một **approver prod** khác người hay chạy lệnh,
để lệnh prod có người duyệt.

![Thành viên của team-paas](images/user-guide/05-thanh-vien.png)

### 3.2 Kết nối công cụ

**Công cụ → Kết nối**: chọn template (Kubernetes, Prometheus, Alertmanager, Grafana, Elasticsearch/Kibana, PostgreSQL, MySQL,
OpenStack, GitLab, Web, HTTP API), đặt tên ngắn (tên này thành tiền tố của công cụ, ví dụ `k8s.kubectl_read`), chọn phạm vi:

- **Dùng chung (tenant)**: cả đội dùng, chỉ tenant admin tạo và sửa.
- **Cá nhân (chỉ mình tôi)**: chỉ người tạo thấy và dùng.

Chọn môi trường mà kết nối phục vụ (dev, staging, prod), điền URL và secret. Secret được mã hóa và không bao giờ hiện lại; khi sửa,
để trống ô secret là giữ giá trị cũ.

![Tạo kết nối từ template](images/user-guide/07-tao-ket-noi.png)

Bấm **Kiểm tra** trên thẻ kết nối để thử gọi thật. Công cụ đọc (R0, R1) bật ngay; công cụ ghi và xóa mặc định tắt, tenant admin phải
bật ở **Danh mục & quyền**. Với Kubernetes, bấm **Quyền Kubernetes** để aiops tạo ServiceAccount và Role riêng cho nhóm đọc, ghi, quản
trị. RBAC của cụm là lớp giới hạn cuối cùng, kể cả khi chính sách cấu hình sai.

![Các kết nối dùng chung của team-paas](images/user-guide/06-ket-noi.png)

**Danh mục & quyền**: từng công cụ có mức rủi ro (R0 đọc nhẹ … R4 quản trị), môi trường và vai trò được dùng. Ở đây chỉ siết thêm
được (tắt, nâng mức, thu hẹp), không nới quá template.

![Danh mục công cụ và quyền](images/user-guide/08-danh-muc.png)

> Kết nối tới địa chỉ mạng nội bộ (10.x, 172.16–31.x, 192.168.x) bị chặn cho tới khi org admin bật *cho phép mạng nội bộ* trên
> kết nối đó.

### 3.3 Chính sách

**Cài đặt → Chính sách**: ma trận mức rủi ro × môi trường quyết định lệnh nào tự chạy, lệnh nào để auto mode xét, lệnh nào luôn
hỏi người hoặc bị chặn. Ở prod, mọi lệnh từ R2 trở lên luôn cần người duyệt. Tenant chỉ siết được so với chính sách gốc. Các nút
nhanh: **Bật change freeze** (mọi lệnh ghi phải hỏi), **Bắt buộc người khác duyệt lệnh**, và **Dừng mọi lệnh tự chạy** khi cần
dừng gấp. **Luật auto mode** cho phép viết bằng chữ những việc agent được tự làm hoặc không được làm, theo ngữ cảnh của đội.

![Chính sách hiệu lực của tenant](images/user-guide/09-chinh-sach.png)

### 3.4 Luồng cảnh báo và sự cố

**Cài đặt → Cảnh báo**: bật **luồng tự xử lý cảnh báo**, chọn nguồn (kết nối Alertmanager hoặc Prometheus của đội), nhãn dùng để
gom cảnh báo thành sự cố (mặc định `cluster, namespace`), và môi trường nào được tự xử lý. Sự cố mới được điều tra bằng lệnh chỉ
đọc; hành động khắc phục vẫn đi qua chính sách ở 3.3, chạy bằng tài khoản bot `aiops-alerts` của riêng tenant.

![Cài đặt cảnh báo](images/user-guide/10-canh-bao.png)

### 3.5 Nạp tri thức của đội

**Tri thức → Nguồn**: dán hoặc tải lên runbook, postmortem, ghi chú dạng markdown. Mỗi mục `#`/`##` được tách thành tri thức (KU)
và trỏ về tài liệu gốc. Tích *Chấp nhận luôn* khi đội bảo đảm nội dung; nếu không, KU vào hàng chờ duyệt. Nút **+ Thêm tri thức**
ở góc phải dùng để ghi nhanh một quy ước hay sự thật.

![Nguồn tri thức đã tải lên](images/user-guide/11-nguon.png)

## 4. Dùng hằng ngày

### 4.1 Chat với agent

Nhắn yêu cầu bằng tiếng Việt, chọn môi trường ở ô dưới khung nhập (dev, staging, prod). Mỗi lệnh agent chạy hiện thành một dòng có
thể mở ra xem kết quả. Dưới câu trả lời là các nút chép, đánh giá đúng/sai, sửa, lưu thành tri thức, đánh dấu, chạy lại, cùng số
KU đã được nạp vào lượt đó.

![Chat: liệt kê pod](images/user-guide/12-chat.png)

Nói *"nhớ rằng …"* để agent ghi một sự thật hoặc quy ước. Luồng học đưa nó thành ứng viên tri thức chờ tenant admin duyệt.

### 4.2 Duyệt lệnh

Lệnh cần người duyệt hiện thành thẻ ngay trong chat, kèm lệnh cụ thể, mức rủi ro và cách hoàn tác. Người có vai trò approver đúng
môi trường chọn:

1. **Chạy** lệnh này một lần.
2. **Chạy, và cho phép** cùng công cụ ở cùng namespace trong 1 giờ.
3. **Từ chối**. Có ghi chú thì agent làm tiếp theo ghi chú; không ghi chú thì agent dừng.

![Lệnh prod chờ duyệt trong chat](images/user-guide/13-chat-cho-duyet.png)

Approver thấy mọi lệnh đang chờ của tenant ở tab **Duyệt lệnh**. Lệnh chờ quá hạn thì tự hết hạn.

![Tab Duyệt lệnh của approver prod](images/user-guide/14-duyet-lenh.png)

### 4.3 Sự cố

Tab **Sự cố** liệt kê sự cố gom từ cảnh báo của đội, mặc định lọc *Cần người xử lý*. Dòng trên cùng cho biết lần lấy cảnh báo gần
nhất và số cảnh báo theo từng nguồn.

![Danh sách sự cố](images/user-guide/15-su-co.png)

Mở một sự cố để xem ba phần:

- **Diễn biến**: topology bị ảnh hưởng, dòng sự kiện (cảnh báo, lượt điều tra, lệnh đã chạy), mốc thời gian.
- **Nguyên nhân**: kết luận và chuỗi 5 Whys, mỗi mắt xích trỏ về bằng chứng (`S1`, `S2`… là bước điều tra, `CB` là cảnh báo). Mắt
  xích không có căn cứ được coi là giả thuyết. Người xác nhận hoặc sửa chuỗi, đánh giá mức độ ảnh hưởng.
- **Xử lý**: hành động agent đề xuất kèm kết quả chạy thử, bấm **Duyệt và chạy** hoặc **Từ chối** (ghi lý do); việc cần người làm;
  lệnh đã chạy và kết quả kiểm tra lại.

Bấm **Mở hội thoại điều tra** để hỏi tiếp agent ngay trong khung chat; hội thoại này dùng chung cho cả tenant.

![Diễn biến của sự cố](images/user-guide/16-su-co-chi-tiet.png)

![Nguyên nhân và chuỗi 5 Whys](images/user-guide/16b-nguyen-nhan.png)

![Hành động đang chờ](images/user-guide/16c-xu-ly.png)

### 4.4 Tri thức

- **Tri thức**: danh sách KU, lọc theo ứng viên, hiệu lực, hết hiệu lực, bị loại. Tenant admin **Chấp nhận** hoặc **Loại** ứng viên
  (phím `a`, `x`), hoặc chọn nhiều rồi làm một lần.
- **Đồ thị**: thực thể (dịch vụ, namespace…) là ngôi sao, KU là hành tinh quanh nó. Ô tra cứu cho biết agent sẽ nạp KU nào nếu được
  hỏi câu đó.
- **Runbook**: playbook, quy ước core và trang cho từng thực thể, được biên dịch tự động từ KU đang hiệu lực. Có lịch sử publish
  và nút hoàn tác.

![Danh sách tri thức chờ duyệt](images/user-guide/17-tri-thuc.png)

![Đồ thị tri thức](images/user-guide/18-do-thi.png)

![Runbook biên dịch từ tri thức](images/user-guide/19-runbook.png)

## 5. Tách biệt giữa các đội

**Riêng từng tenant**: kết nối và secret, công cụ học được, tri thức (KU, nguồn, runbook là repo git riêng), chính sách, luồng cảnh
báo và sự cố, hội thoại, lệnh chờ duyệt, audit, quota. Mọi truy vấn đều lọc theo tenant, và API kiểm tra thành viên trước khi đọc.
Người của team-paas không thấy gì của team-iaas, trừ khi được thêm vào tenant đó.

**Dùng chung toàn tổ chức**, do org admin quản lý: tài khoản đăng nhập, cấu hình LLM (key và model), proxy PAC, quyền cho kết nối
vào mạng nội bộ.

Vì vậy, một đội mới chỉ cần org admin làm một lần các bước ở phần 2, và quay lại nhờ khi:

- cần tài khoản cho người mới vào đội (tenant admin chỉ thêm được tài khoản đã có);
- kết nối trỏ vào địa chỉ mạng nội bộ;
- cần nâng quota.

## Chụp lại ảnh

Ảnh trong `docs/images/user-guide/` chụp từ bản demo trên hạ tầng giả, không chứa dữ liệu thật. Khi giao diện đổi, chạy bản demo
với một thư mục dữ liệu mới (script nạp dữ liệu mẫu từ đầu), rồi chụp lại bằng Chrome headless (cần `google-chrome` và Node ≥ 22):

```sh
DEMO=$(mktemp -d) && chmod 777 "$DEMO"
docker run --rm -d --name aiops-demo -p 127.0.0.1:8001:8000 -v "$PWD":/src -v "$DEMO":/demo -w /src -e HOME=/tmp -e PYTHONPATH=/src:/src/tests \
  aiops:local sh -c 'pip install --user -q -r requirements-dev.txt && python scripts/demo_server.py /demo'
docker logs -f aiops-demo   # chờ dòng "demo sẵn sàng", rồi Ctrl+C
node scripts/user_guide_shots.mjs scripts/user_guide_shots.json docs/images/user-guide
docker stop aiops-demo
```

Danh sách ảnh (tài khoản, màn, tên file) nằm trong `scripts/user_guide_shots.json`. Muốn tự xem thì mở `http://127.0.0.1:8001`,
đăng nhập bằng `admin`, `paas-lead`, `paas-dev` hoặc `paas-oncall` với mật khẩu `DEMO_PASSWORD` trong `scripts/demo_server.py`.
