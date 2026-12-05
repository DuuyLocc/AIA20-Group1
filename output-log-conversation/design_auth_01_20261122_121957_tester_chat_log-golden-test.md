# Chat log - Tester Test Cases

- **File phân tích:** `design_auth_01.md`

## User

Điều kiện để đăng nhập thất bại và bị khóa tài liệu là gì?

## Assistant

Theo tài liệu design_auth_01.md, có hai quy tắc chính liên quan đến việc khóa tài khoản hoặc từ chối đăng nhập do thất bại: 1. Khóa tài khoản tạm thời (BR-02): Nếu người dùng nhập sai mật khẩu 5 lần liên tiếp, tài khoản sẽ bị tạm khóa trong 15 phút. 2. Giới hạn đăng nhập theo IP (BR-06): Nếu một IP có 10 lần xác thực thất bại trong 15 phút, hệ thống sẽ từ chối các yêu cầu đăng nhập tiếp theo từ IP đó trong thời gian còn lại của cửa sổ 15 phút (quy tắc này độc lập với BR-02).

**Nguồn:** `design_auth_01.md#5. Xử lý ngoại lệ & Quy tắc nghiệp vụ (Business Rules & Exception Handling)`

## User

Hồ sơ cá nhân ở chế độ private được hiển thị như thế nào?

## Assistant

Theo tài liệu thiết kế, hồ sơ ở chế độ PRIVATE chỉ hiển thị đầy đủ thông tin cho chính chủ hồ sơ đó.

**Nguồn:** `design_profile_social_graph.md#2. Hồ sơ người dùng`

## User

Trong các test case đã gen ra, có bao nhiêu case abnormal?

## Assistant

Trong `test_cases.md` có 14 case ngoài `Happy Path` (Type: Business, Negative, Security, Validation). Mình đang hiểu “abnormal” theo cách tính này vì output không có Type `Abnormal` riêng.

**Nguồn:** `test_cases.md#Bảng Test Case: Chức năng Đăng nhập (AUTH_01)`
