# Tiny Second-hand Shopping Platform

보안을 우선으로 설계한 소규모 중고거래 웹 플랫폼입니다. 회원가입, 로그인, 상품 등록·검색·조회, 1:1 메시지, 신고·자동 차단, 잔액 기반 송금, 관리자 관리 기능을 제공합니다.

## 실행

Python 3.11 이상이 필요합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# .env의 SECRET_KEY를 충분히 긴 임의 문자열로 변경
python app.py
```

`http://127.0.0.1:5000`을 엽니다. 첫 실행 시 관리자 계정 `admin` / `ChangeMe!12345`가 만들어집니다. 즉시 비밀번호를 변경하세요.

## 보안

- scrypt 비밀번호 해시, CSRF 토큰, HttpOnly/SameSite 세션 쿠키
- 매개변수화 SQL, Jinja 자동 이스케이프, 서버측 권한·소유권 검증
- 로그인·메시지·송금·신고 속도 제한 및 원자적 송금 트랜잭션

## 테스트

```powershell
python -m unittest discover -s tests -v
```

## GitHub 공개 저장소 업로드

`.env`, `instance/`를 커밋하지 마세요. GitHub에서 빈 **Public** 저장소를 만든 후 실행합니다.

```powershell
git init
git add .
git commit -m "Initial secure marketplace"
git branch -M main
git remote add origin https://github.com/<YOUR_ID>/<REPOSITORY>.git
git push -u origin main
```

문서: [SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md)
