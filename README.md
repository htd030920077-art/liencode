# LienCode · 17 agent · Groq/Qwen Free và OpenRouter

Dự án mới có 1 Quản lý, 3 Tổ trưởng, 12 nhân viên và 1 AI độc lập tên "Tôi". Quản lý giao việc cho các tổ. Tổ trưởng phân công từng nhân viên của tổ, xem lại mã và trả việc nếu cần. Sau khi tổng hợp, "Tôi" thực hiện rà soát tĩnh độc lập theo tám nhóm tiêu chí, trả danh sách lỗi có mức độ, tệp, bằng chứng, hướng sửa và test hồi quy. Có lỗi thì quay lại Quản lý. Không có trình chạy ứng dụng tạo ra, vì vậy kiểm thử runtime luôn là chưa thử.

## API miễn phí: Groq + Qwen (mặc định), OpenRouter (tùy chọn)

- Mở [Groq API Keys](https://console.groq.com/keys), xác nhận tổ chức đang ở Free, không nâng cấp Developer hoặc bật thanh toán. Tạo khóa riêng cho LienCode. Trong **Kết nối AI → Quản lý API → Groq**, nhập khóa, xác nhận Free và lưu. Model cố định `qwen/qwen3.8-27b`. Khóa mã hóa, không hiển thị lại; lưu cấu hình không gọi API.
- Dự án API thật mới mặc định dùng Groq cho cả 17 chức vụ hoặc một agent. Có thể chủ động chọn OpenRouter và model `qwen/qwen3.8-27b:free` thay thế. Dự án đã lưu giữ nguyên nhà cung cấp, tuyệt đối không tự đổi model/nhà cung cấp sang trả phí.
- Groq: giới hạn nội bộ dùng chung các dự án, lưu bền vững: 100 lần thử/ngày UTC, 10 lần/phút, dự phòng tối đa 8.000 token/phút & 200.000 token/ngày. Ước lượng dựa trên byte UTF-8 (xấp xỉ 2 byte/token và phần dự phòng) cùng trần đầu ra, đối chiếu token thực sau phản hồi thành công. Groq vẫn có quyền giới hạn theo tokenizer và quota thực tế. Chạm hạn mức thì chờ tự động và giữ nguyên điểm lưu. Tổ chức Groq có thể có giới hạn thấp hơn hoặc dùng hạn mức ở nơi khác; HTTP 429 từ Groq vẫn được xử lý. Agent chỉ nhận các tệp đầy đủ liên quan vừa ngân sách, danh sách phần còn lại và trích đoạn chỉ đọc; máy chủ chặn sửa tệp chưa đọc đầy đủ. Lịch sử đầy đủ và toàn bộ mã vẫn lưu trong checkpoint. Một nhiệm vụ có thể chia thành các lượt nhỏ, lưu mã sau mỗi lượt. AI kiểm duyệt đi qua nhiều nhóm tệp, ghi rõ tệp chỉ đọc một phần; không đánh đồng với kiểm thử runtime. Định dạng Structured Outputs nghiêm ngặt của Qwen khóa các trường JSON theo từng chức vụ; JSON bị cắt/sai sẽ thử lại tối đa 3 lần, không ghi đè điểm lưu. Riêng yêu cầu quá dài có thể vẫn cần rút gọn.
- Groq miễn phí **chỉ khi tài khoản vẫn ở Free**. Groq dùng cùng ID model cho các cấp tài khoản; LienCode không xác minh được cấp tài khoản qua key và không có tham số giá 0 như OpenRouter. Không bật billing hoặc nâng cấp; nếu đã nâng cấp, gỡ khóa Groq trước khi chạy. Đặt biến `GROQ_FREE_PLAN_CONFIRMED=1` chỉ khi đã kiểm tra gói Free nếu cấu hình qua env.
- OpenRouter: ID phải kết thúc `:free`, trần giá 0, tắt fallback, tối đa 50 lần thử/ngày UTC. Các khóa OpenAI, Claude, DeepSeek và Qwen direct đã lưu không bị xóa, nhưng mặc định bị chặn gọi. Không bật `LIENCODE_ALLOW_PAID_API=1`.
- Đợi hạn mức ngày UTC đến khoảng 07:00 giờ Việt Nam. Render/Neon Free có giới hạn riêng; không bảo đảm 24/7. Chỉ gửi mã/yêu cầu đến nhà cung cấp khi xác nhận bắt đầu. Không đưa bí mật vào mã. Kiểm thử offline không xác nhận quota/tài khoản/model thực tế.

## Kết nối API trong ứng dụng

1. Đăng nhập LienCode, mở **Kết nối AI → Quản lý API**. Chọn Groq (Free), OpenRouter (model :free) hoặc OpenAI, Claude, DeepSeek, Qwen (lưu cấu hình, mặc định không gọi), mở đường dẫn console chính thức. Tạo khóa bằng tài khoản của bạn theo quy trình của nhà cung cấp. Chọn một model văn bản hỗ trợ JSON, có quyền sử dụng.
2. Nhập API Key và ID model vào LienCode. Lưu không gửi yêu cầu đến nhà cung cấp. Các khóa được mã hóa (Fernet, PBKDF2) lưu trong bảng riêng, không đưa vào lịch sử dự án, không trả lại API hoặc xuất ra GitHub. Khóa mã hóa lấy từ LIENCODE_VAULT_KEY nếu có, nếu không dùng mật khẩu máy chủ; phải giữ nguyên bí mật mã hóa khi thay đổi cấu hình hoặc cần nhập lại khóa. Nên đặt LIENCODE_VAULT_KEY riêng khi triển khai mới. Không đưa mật khẩu hoặc token lên GitHub.
3. Dự án mới: chọn nhóm 17 agent, chọn mô phỏng hoặc API thật. Mục Phân công chức vụ cho phép chọn một hãng cho mỗi chức vụ hoặc gán tất cả cho cùng một hãng. Ở mô phỏng, Quản lý và Tôi mặc định OpenAI; khi tạo dự án API miễn phí, mặc định mọi chức vụ Groq (Qwen). Mô phỏng đầy đủ 21 lượt (trưởng nhóm phân công, mỗi tổ giao việc + 4 nhân viên + duyệt, Quản lý tổng hợp + Tôi kiểm duyệt). Dự án cũ giữ quy trình cũ.
4. Trước khi bắt đầu API thật, ứng dụng yêu cầu xác nhận gửi mã/yêu cầu cho những nhà cung cấp đã chọn và chi phí có thể phát sinh. Nếu hết hạn mức, hệ thống dừng hoặc đợi theo giới hạn của nhà cung cấp; không tự đổi hãng hoặc tài khoản. Giới hạn lượt là số lượt đã lưu, không phải giới hạn tiền. Mã thật chỉ được gửi khi chạy dự án API thật.
5. Gỡ hoặc thay khóa sau khi dừng các dự án đang hoạt động. Cấu hình chỉ dùng cho một người vận hành có mật khẩu máy chủ. Gói Free Render/Neon vẫn có hạn mức, không bảo đảm 24/7.

Kiểm thử: python3 -m unittest -v test_app test_demo test_team test_connections test_openrouter test_groq. Chưa kiểm thử API với khóa thực.

## Tài liệu các phiên bản cũ

# LienCode · Đội 13 agent

Chọn Dự án mới → OpenAI + 12 chuyên gia → 14 lượt. Demo cố định gồm 1 lượt phân công, 12 báo cáo và 1 lượt duyệt. Chế độ đơn giữ bài mẫu hai lượt. Dự án cũ tiếp tục chế độ cũ. Không chuyển dự án mô phỏng thành dự án dùng API thật.

Ở chế độ thật, model OpenAI qua Responses API phân công 1–12 nhiệm vụ cần thiết và duyệt lại, có thể yêu cầu sửa. DeepSeek đảm nhiệm dữ liệu, API, logic và kiểm thử. Claude phụ trách kiến trúc, tích hợp, chất lượng và bảo vệ dữ liệu. Qwen phụ trách UX, giao diện, di động và tài liệu. Các vai trò dùng chung model của từng hãng, chạy tuần tự. Không chạy mã sinh ra. Lượt lỗi có thể vẫn tính phí và không nằm trong số token đã lưu. Giới hạn lượt không phải giới hạn tiền.

## Tài liệu lịch sử: bật hãng trả phí chỉ khi người vận hành chủ động cho phép

Trong bản hiện tại, các hãng trả phí đều bị chặn mặc định. Không dùng hướng dẫn này khi mục tiêu là miễn phí.

Trong Environment của dịch vụ, đặt từng cặp khóa và ID model mà tài khoản được phép gọi. Không gửi khóa vào chat hoặc commit lên GitHub.

| Hãng | Khóa | ID model |
|---|---|---|
| OpenAI | OPENAI_API_KEY | OPENAI_MODEL |
| Claude | ANTHROPIC_API_KEY | ANTHROPIC_MODEL |
| DeepSeek | DEEPSEEK_API_KEY | DEEPSEEK_MODEL |
| Qwen (Alibaba Model Studio Singapore) | QWEN_API_KEY | QWEN_MODEL |

Chọn model văn bản hỗ trợ API tương ứng và đầu ra JSON. Đặt LIENCODE_DEMO=0, lưu và triển khai lại. Giữ DATABASE_URL, LIENCODE_PASSWORD và REQUIRE_POSTGRES. Mở lại app và tạo dự án mới. Mỗi nhà cung cấp được phân công nhận toàn bộ tệp đã nhập, yêu cầu và lịch sử gần đây. Chỉ dùng mã được phép chia sẻ và loại bỏ bí mật trước khi nhập. Không cần GitHub token cho dự án trống. Chưa xác minh bằng khóa thật.

## Dùng thử trên Android với Render Free và Neon Free

1. Tạo dự án miễn phí riêng ở https://console.neon.tech rồi chọn Connect và sao chép connection string PostgreSQL đầy đủ có SSL. Giữ kín thông tin này.
2. [Triển khai Render Free](https://render.com/deploy?repo=https://github.com/htd030920077-art/liencode). Kiểm tra gói Free, nhập chuỗi Neon vào DATABASE_URL ở Render. Không đưa chuỗi vào GitHub hoặc chat. Chỉ chạy một instance.
3. Khi Live, lấy địa chỉ HTTPS và xem LIENCODE_PASSWORD tự sinh trong Environment. Nhập vào app. Không dùng mật khẩu GitHub.
4. Tạo dự án trống với giới hạn 1 lượt, chạy rồi mở lại app. Bấm +5 lượt rồi tiếp tục để thấy 2 tệp và 0 token. Đây là hai bước mẫu cố định, không có AI thật. Demo vô hiệu hóa cả API AI lẫn token GitHub.
5. Render Free có thể ngủ sau 15 phút không có yêu cầu. Dữ liệu nằm trên Neon, lượt bị gián đoạn sẽ cần tiếp tục thủ công. Tuân thủ hạn mức miễn phí của cả hai, không nâng cấp nếu chưa muốn trả tiền. Khi cập nhật mã hãy dừng việc đang chạy trước khi triển khai lại thủ công.
6. Chỉ khi muốn dùng API thật và chấp nhận phí riêng, đặt LIENCODE_DEMO=0, thêm khóa và model theo hướng dẫn dưới đây. Với Render giữ nguyên DATABASE_URL và REQUIRE_POSTGRES=1. Dùng dự án mới cho công việc thật.

# LienCode 1.0 — Android + máy chủ điều phối AI

Bản MVP một người dùng. Android là bảng điều khiển WebView riêng, máy chủ Python chạy công việc và giữ dữ liệu SQLite. Không cần để điện thoại sáng màn hình. Không có cơ chế đăng nhập nhiều tài khoản ChatGPT hoặc luân phiên tài khoản nhằm vượt hạn mức. Kết nối bằng một khóa API OpenAI hợp lệ; khi API giới hạn, hàng đợi chờ và thử lại có giới hạn. Khi hết ngân sách/hạn mức, hệ thống dừng.

## 1. Cài máy chủ để dùng app Android

Cần VPS Linux hoặc máy chủ luôn bật, Docker + Docker Compose, tên miền trỏ DNS A/AAAA đến máy chủ và mở TCP 80/443. Caddy lấy chứng chỉ HTTPS. Không công khai máy chủ Python trực tiếp qua HTTP.

1. Giải nén source. Trong thư mục có `compose.yaml`, chạy:
   ```sh
   cp .env.example .env
   chmod 600 .env
   python3 -c 'import secrets;print(secrets.token_urlsafe(32))'
   ```
2. Mở file `.env`, nhập:
   - `LIENCODE_DOMAIN`: tên miền thật (không có https://).
   - `LIENCODE_PASSWORD`: mật khẩu dài ngẫu nhiên đã tạo. Không gửi mật khẩu vào chat hoặc GitHub.
   - `OPENAI_API_KEY`: khóa từ https://platform.openai.com/api-keys . Cấu hình thanh toán/hạn mức trên nền tảng API; gói ChatGPT Plus không phải tín dụng API.
   - `OPENAI_MODEL`: tên model thuộc dự án API của bạn, có hỗ trợ Responses API. Xem model hiện có tại https://platform.openai.com/docs/models.
   - `GITHUB_TOKEN`: fine-grained PAT tại https://github.com/settings/personal-access-tokens/new ; chọn đúng kho, quyền Contents: Read and write, Metadata: Read. Không cần quyền Workflows hoặc quản trị kho. Kho phải có ít nhất 1 commit.
3. Chạy `docker compose up -d --build`. Kiểm tra `docker compose logs --tail=60`.
4. Mở https://tên-miền trên trình duyệt. Nếu máy chủ đã hoạt động, cài APK Android, nhập cùng địa chỉ HTTPS vào nút Máy chủ. Nhập mật khẩu LienCode ở màn hình đăng nhập (không phải mật khẩu ChatGPT).
5. Duy trì VPS đang chạy. Sao lưu volume `liencode_data` định kỳ khi dịch vụ đã dừng hoặc bằng công cụ backup SQLite. Không chạy nhiều bản worker cùng một database. Khóa API nằm ở môi trường máy chủ, không nằm trong APK.

Nếu chưa có VPS / tên miền, có thể thử web UI trên máy tính cục bộ: 
```sh
cd server
export LIENCODE_PASSWORD='replace-this-local-test-password'
export OPENAI_API_KEY='YOUR_KEY'
export OPENAI_MODEL='YOUR_RESPONSES_MODEL'
export GITHUB_TOKEN='YOUR_REPO_TOKEN'
python3 app.py
```
Mở http://127.0.0.1:8080 trên chính máy tính. Android chỉ nhận HTTPS và không truy cập localhost của máy tính.

## 2. Dùng hệ thống

- Tạo dự án, nêu cụ thể yêu cầu. Nếu muốn chỉnh kho GitHub có sẵn, nhập owner/repo ngay khi tạo. Để trống kho thì AI tạo mã mới và có thể xuất checkpoint JSON, nhưng không đăng GitHub từ dự án chưa kết nối.
- Chọn 1–20 lượt ban đầu. Mỗi lượt gọi API một lần và áp dụng tối đa 8 tệp văn bản đầy đủ.
- Bắt đầu. Máy chủ lưu mã, tóm tắt, bước tiếp theo, nhật ký và số token do lượt thành công báo cáo; lượt sau nhận lại các dữ liệu đó. Thanh tiến độ là số lượt đã dùng, không phải phần trăm dự án hoàn thành.
- Tạm dừng tránh gửi lượt mới; yêu cầu đang gửi có thể hoàn thành. Sau mất kết nối, điện thoại đăng nhập lại vẫn thấy dữ liệu trên máy chủ. Sau khi máy chủ khởi động lại giữa một lượt, dự án chuyển sang tạm dừng để tránh lặp bất ngờ.
- Nếu hết nhịp tạo mã, tăng 5 lượt và tiếp tục. Tổng tối đa 100 lượt/dự án. HTTP 429 tạm thời hoặc lỗi máy chủ từ xa thử lại tối đa 3 lần với thời gian chờ, lỗi thiếu quota dừng để xử lý billing. Chi phí phát sinh tùy API; token trong ứng dụng chỉ là thống kê lượt đã lưu, không phải hóa đơn hoặc giới hạn USD cứng.
- Duyệt mã nguồn và xuất checkpoint JSON (có thể chứa mã riêng; bảo quản an toàn). Nếu AI ghi nhận xong, đó chỉ là nhận định của AI, không phải kết quả kiểm thử. Mã có thể cần sửa.
- Nhấn Đăng nhánh GitHub khi đã rà soát mã và dự án không chạy. App sẽ hỏi xác nhận, tạo commit dựa trên snapshot ban đầu rồi tạo nhánh mới `liencode/...`. Không ghi vào main/master, không force push, không tự tạo PR, không triển khai. Để hợp nhất, kiểm tra diff, thử nghiệm rồi tạo PR trên GitHub.
- App nhập tối đa 60 tệp / 120.000 ký tự (từng tệp tối đa 30.000); tệp lớn, nhị phân, executable, symlink, .github, .env và tên tệp khóa nhạy cảm bị bỏ qua. Không được ghi đè các path bị bỏ qua, không có xóa tệp. Dự án lớn nên chia thành repository/phần nhỏ. Kho riêng cần được phép gửi nội dung cho AI. Các bí mật với tên tệp bất thường vẫn có thể tồn tại trong mã; phải rà soát kho trước khi nhập.

## 3. Xây dựng Android

Android 8.0+ (API 26), target API 35, không SDK bên thứ ba. APK phát hành kèm là bản ký phát triển, không có chữ ký Play Store. Cài file APK từ nguồn tin cậy; điện thoại có thể yêu cầu quyền cài ứng dụng không rõ nguồn. 
- Android Studio: mở thư mục `android`, đồng bộ Gradle và Build APK.
- Hoặc đưa source vào repo của bạn, bật GitHub Actions, chạy workflow Build Android APK và tải artifact. Workflow chưa được chạy thực tế.
- Hoặc dùng `android/build-apk.sh` với JDK, Android SDK build tools, android.jar và keystore do bạn tự quản lý. Không kèm private keystore; APK bản dựng mới ký khác có thể cần gỡ bản cũ trước khi cài, cấu hình cục bộ mất nhưng SQLite máy chủ không mất.

## 4. Kiểm tra và giới hạn

`cd server && python3 -m unittest -v test_app`
- Unit tests: checkpoint, giới hạn lượt, delay 429, quota, path traversal, pause in-flight, GitHub tạo nhánh mock, xác thực HTTP.
- Không có thông tin tài khoản thật, không gọi API trả phí hoặc viết mã vào GitHub thật trong kiểm thử.
- MVP không chạy shell hoặc mã do AI tạo, không kiểm thử tự động ứng dụng được tạo, không cài dependencies, không đăng nhập ChatGPT Free/Plus, không có hệ thống nhiều người dùng. Không đảm bảo AI hoàn thành mọi yêu cầu.
- Không có auto-scaling, số liệu ngân sách tiền chính xác, tải lên checkpoint để khôi phục, thông báo push hoặc triển khai server tự động. Bảo mật hệ thống phù hợp demo cá nhân: HTTPS, mật khẩu ngẫu nhiên, không expose HTTP; cần bổ sung auth/rate limit/giám sát trước dùng công khai.
- APK kèm theo đã biên dịch thành công bằng Android build tools 35.0.0 và được apksigner xác minh v2/v3. Chưa chạy trên điện thoại/emulator thật. Kiểm thử giao diện bằng Chromium chưa chạy được trong môi trường tạo bản này vì không có trình duyệt khả dụng. Mã JavaScript đã qua node --check.
