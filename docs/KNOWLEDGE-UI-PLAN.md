# Giao diện tri thức (kế hoạch)

Bản 2026-11-30 (phác 2026-11-28). Phạm vi: mục **Tri thức** trong `aiops/static/app.js` (`knowledgeUnitsView`, `lintCard`, `mergeProposalsCard`,
`knowledgeGraphView`, `compiledView`, `knowledgeSourcesView`) và vài endpoint nhỏ trong `api.py`. Không đổi cách học, truy xuất hay biên dịch.

## Hiện trạng và vấn đề

Bốn tab con: `Đồ thị (L3)` · `Tri thức (L1)` · `Runbook (L2)` · `Nguồn`.

1. Tab L1 chồng ba việc lên một trang: duyệt ứng viên, bảo trì kho (lint, dedup, tổng hợp) và xem KU. Danh sách KU nằm dưới cùng,
   sau thẻ lint, đề xuất gộp, khung lịch sử, thanh chọn hàng loạt và đề xuất tổng hợp.
2. Không có chỗ trả lời "cần làm gì bây giờ": số ứng viên, mâu thuẫn, đề xuất gộp nằm rải rác, không có badge trên tab.
3. Thẻ KU dày (4 badge, nội dung đầy đủ, chỉ số, nút); không tìm theo chữ, không sắp xếp, không phân trang (API cắt ở 500).
4. "Lịch sử" hiện ở khung `detail` đầu trang, xa thẻ vừa bấm.
5. Không sửa được KU; sửa một chữ trong ứng viên phải loại rồi thêm lại.
6. Mâu thuẫn trong lint chỉ là dòng chữ `"A" ↔ "B"`, không có nút chọn bên đúng.
7. Ba kiểu gộp (đề xuất dedup, tổng hợp trùng lặp, gộp thực thể) có ba giao diện gần giống nhau; `groupCard` và `mergeProposalsCard` lặp mã.
8. Đồ thị SVG cố định 760×520, `kg-split` đổi bố cục theo viewport (900px) chứ không theo khung chứa, trong khi màn giờ mở ở khung
   bên cạnh chat nên thường hẹp.
9. Giá trị thô lộ ra UI: `source_trust` (`verified_tool`…), loại KU tiếng Anh, `op` trong lịch sử. `pendingSection` và
   `mergeProposalsCard` mỗi chỗ có bảng nhãn riêng.
10. Thêm KU ở trang tri thức chỉ có `input` một dòng, loại KU tiếng Anh, không có "Áp dụng khi", phạm vi hay thực thể; trong khi nút
    "Lưu vào tri thức" ở chat (`chat.js`) đã có form tốt hơn. Hai form không dùng chung mã.
11. Thêm KU không báo trước là đã có KU nói cùng điều, nên dễ sinh bản trùng để dedup gộp lại sau.
12. Chỉ thêm được từ tab L1; xem một thực thể trên đồ thị không có lối "thêm tri thức về thực thể này".

## Giai đoạn

### 1. Nhãn và thành phần dùng chung (E)

- Một bảng nhãn chung trong `app.js`: `TRUST_LABEL`, `KIND_LABEL` (đã có, dùng cho mọi badge loại), `KU_OP_LABEL`. Bỏ các bảng riêng
  trong `pendingSection`, `mergeProposalsCard`.
- `kuBadges(k)`: badge loại cùng màu `KIND_CLASS` như đồ thị, trạng thái, nguồn bằng lời.
- `mergeCard({ members, draft, onApply, onSkip, actions })`: một thẻ gộp cho cả dedup và tổng hợp (danh sách gốc, bản gộp sửa được,
  nút). Gộp thực thể giữ dạng dòng vì không có bản gộp để sửa.
Chỉ frontend.

### 2. Tự bổ sung KU dễ dàng

- **Một form chung `kuForm({ prefill, save, free, canActivate })`** dùng ở trang tri thức, nút "Lưu vào tri thức" trong chat và chi tiết thực thể trên đồ thị.
  Gồm: loại (nhãn tiếng Việt kèm một dòng giải thích và placeholder ví dụ theo loại, vd. quy ước "Luôn/Không bao giờ…", thủ tục là các bước),
  phạm vi (cả nhóm qua cổng duyệt / chỉ mình tôi), tiêu đề, nội dung `textarea`, "Áp dụng khi", thực thể dạng chip có gợi ý từ thực thể đã có.
  Bản nháp được nhớ (`persist`) như hiện nay. Chat vẫn gửi qua `/api/episodes/{id}/knowledge` để giữ nguồn episode và mức tin.
- **Báo trùng khi đang gõ**: `GET /api/ku/similar?text=` (debounce 400 ms) trả tối đa 3 KU active/candidate mà người dùng nhìn thấy, xếp theo
  `cosine(embed(...))` (`knowledge.similar`, ngưỡng 0,3). Từ 0,45 form ghi "có thể trùng": đo trên KU mẫu, cùng ý viết khác được 0,45–0,65.
  Bỏ ý "Xác nhận KU này" (tăng `helpful_cnt`): `helpful_cnt` là phản hồi từ episode, bấm tay sẽ làm sai số đó.
- **Viết tự do**: chế độ "Viết vài ý, để AI tách" gửi đoạn chữ qua đường `/api/knowledge/sources` sẵn có (Curator tách và gộp với KU đã có),
  không cần API mới. Kết quả hiện ngay dưới form khi đọc xong.
- **Lối vào**: nút "+ Thêm tri thức" trên thanh tab con của mục Tri thức (mọi tab, mở form trong ngăn trên cùng), phím `n`; chi tiết thực thể
  có "Thêm tri thức về {thực thể}" điền sẵn thực thể; trạng thái rỗng của Kho có lời mời thêm.
- **Sau khi lưu**: báo rõ KU đi đâu (ứng viên chờ duyệt / ký ức riêng có hiệu lực ngay), form giữ mở để thêm tiếp, tab đang xem vẽ lại.
  Admin có thêm ô "Chấp nhận luôn": `NewKU` nhận `activate`, chỉ admin, gọi `knowledge.promote` sau khi thêm. Lưu từ chat không có ô này
  (câu trả lời có thể dựa trên nội dung ngoài). `POST /api/ku` giờ gọi `link_related` như đường chat.
- Thực thể gợi ý từ `GET /api/knowledge/entities`. Lưu từ chat mà không gắn thực thể thì giữ thực thể của episode như trước.

### 3. Tổ chức lại tab (A)

> Đổi sau khi dùng thử (2026-11-30): tách Chờ duyệt và Kho làm người dùng phải lướt qua mọi đề xuất gộp mới tới ứng viên, trong khi cả hai
> nơi đều duyệt được. Bản đang chạy: `Đồ thị` (mặc định) · `Runbook` · `Tri thức (n)` · `Nguồn` · `Bảo trì`. Tab Tri thức là một danh sách
> cho mọi trạng thái (chip lọc, mặc định Ứng viên với admin), mâu thuẫn và đề xuất gộp thu vào dải "Cần quyết định" đóng sẵn ở đầu, đề xuất
> gộp chỉ tải khi mở dải. Link cũ `units`, `inbox`, `store` chuyển về `ku`. Phần dưới giữ lại để thấy bản đầu.

Tab con bản đầu: `Chờ duyệt (n)` · `Kho` · `Đồ thị` · `Runbook` · `Nguồn` · `Bảo trì` (chỉ admin).

- **Chờ duyệt**: ứng viên, mâu thuẫn, đề xuất gộp, kết quả tổng hợp đang mở. Thứ tự: mâu thuẫn → đề xuất gộp → ứng viên.
  Người không phải admin thấy tab này ở dạng chỉ đọc: không có ô chọn, nút duyệt hay phím tắt duyệt.
- **Kho**: xem và tra KU mọi trạng thái (giai đoạn 4).
- **Bảo trì**: thẻ lint (phần còn lại sau khi mâu thuẫn chuyển sang Chờ duyệt), nút tìm KU trùng, "Chạy học ngay".
- Badge số trên tab Chờ duyệt: số ứng viên + số đề xuất gộp (bên mới của mâu thuẫn đã là ứng viên nên không cộng lần nữa).
  `GET /api/knowledge/inbox` đếm hai số đó và trả danh sách mâu thuẫn tính lúc gọi (báo cáo lint chỉ chạy mỗi ngày); người không phải
  admin chỉ nhận số ứng viên.
- "Lịch sử" của KU mở ngay dưới thẻ (làm sớm từ giai đoạn 4), bỏ khung `detail` đầu trang.
- Giữ tương thích URL: `units` → `inbox` qua `OLD_TABS`, như đã làm với `compile`.

### 4. Danh sách KU gọn (B)

- Mỗi KU một dòng: chấm màu loại, tiêu đề, một dòng nội dung cắt, ✓/✗, thời gian. Bấm thì mở rộng tại chỗ: nội dung đầy đủ,
  "Áp dụng khi", nguồn (`kuSources`), lịch sử với nút hoàn tác. Bỏ khung `detail` đầu trang.
- Ô tìm theo chữ, sắp xếp (mới nhất, ✓ nhiều, ✗ nhiều, tin cậy, lâu chưa dùng), "Tải thêm".
- API: `GET /api/ku` thêm `q` (LIKE trên title/content), `sort`, `offset`; giữ `LIMIT` theo trang. Đây là thay đổi `api.py` nhỏ, không đụng truy xuất.
- Phím tắt trong Chờ duyệt: `j`/`k` di chuyển, `Enter` mở rộng, `a` chấp nhận, `x` loại, `e` sửa (giai đoạn 5). Không bắt phím khi đang gõ
  trong ô nhập. Luôn bật, không có chỗ bật/tắt; có dòng gợi ý phím ở cuối danh sách.
- Thanh chọn hàng loạt giữ nguyên hành vi, chỉ hiện khi lọc Ứng viên.
- Đã làm: dòng gọn dùng chung `kuRow` ở tab Tri thức và danh sách dưới đồ thị (mới nhất trước, trừ khi tra cứu thì theo điểm); phím chạy
  khi danh sách đang trên trang. `GET /api/ku` nhận `q`, `sort`, `offset`, `limit` (≤500); `%` và `_` trong `q` là chữ thường.
- Runbook (thêm theo góp ý): cây file kiểu GitHub (thư mục gập/mở nhớ theo trình duyệt, lọc theo tên, file đang xem tô đậm), nội dung
  render markdown kèm nút xem thô; khung hẹp thì cây nằm trên. Lịch sử publish và golden task gập lại.

### 5. Duyệt tốt hơn (C)

- **Sửa KU**: `PATCH /api/ku/{id}` nhận `title`, `content`, `applies_when`, `kind`, `entities`; admin; gọi `knowledge.update(..., op="EDIT")`
  nên có sự kiện, tăng `version`, tính lại embedding, hoàn tác được bằng rollback sẵn có. KU `active` được sửa thẳng, không tạo bản ứng viên
  mới; vì đổi điều agent thấy nên chỉ admin. Thêm `EDIT` vào `KU_OP_LABEL`.
- **Mâu thuẫn**: thẻ đặt hai KU cạnh nhau, ba nút:
  - *Giữ cái mới*: `POST /api/ku/{new}/review {approve: true}`. `promote` đã vô hiệu KU cũ qua cạnh `contradicts`, không cần API mới.
  - *Giữ cái cũ*: `review {approve: false}` trên KU mới.
  - *Giữ cả hai* (không thật sự mâu thuẫn): endpoint mới xóa cạnh `contradicts` rồi promote KU mới.
    Đề xuất `POST /api/knowledge/contradictions/resolve {new_id, old_id, keep: "new"|"old"|"both"}`, gom cả ba trường hợp vào một chỗ.
- `lint.contradictions` trả thêm `content` của hai bên để thẻ không phải gọi `/api/ku/{id}` từng cái.

### 6. Đồ thị co theo khung (D)

- `ResizeObserver` trên `.kg-canvas`: W lấy theo độ rộng khung, H = clamp(0.65·W, 320, 640); chạy lại `fit()`, không chạy lại layout lực.
- Đã làm thêm: kiểu graph view của Obsidian với thực thể là "ngôi sao" (lõi trắng nhỏ, quầng theo số KU, bốn tia ngắn lấp lánh, sắc theo tên) và KU là
  "hành tinh" (chấm nhỏ tô khối theo loại; trước đó là quả cầu và vệ tinh phẳng, trông như bóng đèn), cạnh mảnh, tên dưới nút hiện dần theo zoom, rê chuột làm nổi phần nối liền,
  mô phỏng lực sống khi kéo nút — `forceSim`); lăn chuột trên đồ thị là zoom quanh con trỏ, không cuộn trang; zoom ngữ nghĩa (vị trí theo k, nút
  theo √(k/k₀), chữ cố định) và đặt tên tham lam không đè nhau. Đã thử và bỏ: nút và chữ cỡ cố định (chữ to, chồng nhau), nút vuông/tròn
  có viền và chữ phóng cùng zoom (thô khi phóng); chi tiết nằm cạnh đồ thị khi khung ≥ 1080px, nổi trên góc phải đồ thị khi
  560–1080px, xuống dưới khi hẹp hơn. Dàn lực 1/d², cạnh dài theo bậc thực thể, bước tách chồng lấn.
- `kg-split` dùng container query (`container-type: inline-size` trên khung màn) thay cho `@media (max-width: 900px)`. Khung hẹp thì chi tiết
  hiện thành ngăn kéo dưới đồ thị.
- Danh sách 50 KU dưới đồ thị đổi thành nút chuyển chế độ "Đồ thị / Danh sách", danh sách dùng dòng gọn của giai đoạn 4.

## Test và tài liệu mỗi giai đoạn

- Chỉ sửa `static/*`: `node --check aiops/static/app.js`, xem trên trình duyệt (cả khung bên cạnh chat lẫn toàn màn, giao diện sáng và tối).
- Sửa `api.py`: `test_api.py test_session_state.py`; endpoint mâu thuẫn, `/api/ku/similar` hay `knowledge.py`: thêm `test_knowledge.py test_lint.py`.
  Mỗi endpoint mới có test trong `test_api.py` (quyền admin, KU cá nhân của người khác trả 404, sự kiện được ghi và hoàn tác được).
- Không đổi tri thức gửi kèm lượt nên không cần `golden_score`.
- Mỗi giai đoạn: một mục trong đợt hiện tại của `IMPROVEMENTS.md`; endpoint mới ghi vào `ARCHITECTURE.md` phần API tri thức; cập nhật bảng tiến độ dưới.

## Đã chốt (2026-11-30)

- Người không phải admin thấy tab Chờ duyệt ở dạng chỉ đọc.
- Sửa KU `active` là sửa thẳng (hoàn tác được qua lịch sử), không tạo bản ứng viên mới.
- Phím tắt luôn bật, không có cài đặt bật/tắt.
- Thêm giai đoạn 2: người dùng tự bổ sung KU dễ dàng.

## Tiến độ

| Giai đoạn | Trạng thái | Commit |
| --- | --- | --- |
| 1. Nhãn và thành phần dùng chung | xong | |
| 2. Tự bổ sung KU dễ dàng | xong | |
| 3. Tổ chức lại tab | xong | |
| 4. Danh sách KU gọn | xong (gộp với sửa giai đoạn 3) | |
| 5. Sửa KU, xử lý mâu thuẫn | chưa làm | |
| 6. Đồ thị co theo khung | xong phần co khung và danh sách; còn nút chuyển Đồ thị/Danh sách | |
