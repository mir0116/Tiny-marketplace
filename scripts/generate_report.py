from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'output'/'pdf'; OUT.mkdir(parents=True,exist_ok=True)
FONT='C:/Windows/Fonts/malgun.ttf'; BOLD='C:/Windows/Fonts/malgunbd.ttf'
pdfmetrics.registerFont(TTFont('Korean',FONT)); pdfmetrics.registerFont(TTFont('KoreanBold',BOLD))
styles=getSampleStyleSheet(); styles.add(ParagraphStyle(name='KTitle',fontName='KoreanBold',fontSize=22,leading=32,alignment=TA_CENTER,spaceAfter=18)); styles.add(ParagraphStyle(name='KHead',fontName='KoreanBold',fontSize=14,leading=22,spaceBefore=12,spaceAfter=7)); styles.add(ParagraphStyle(name='KBody',fontName='Korean',fontSize=9.5,leading=16)); styles.add(ParagraphStyle(name='KSmall',fontName='Korean',fontSize=8,leading=12))
def p(x,s='KBody'):return Paragraph(x,styles[s])
def table(rows,widths):
 t=Table([[p(x,'KSmall') for x in r] for r in rows],colWidths=widths,repeatRows=1);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#0f766e')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#94a3b8')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]));return t
story=[p('Tiny Second-hand Shopping Platform','KTitle'),p('시큐어 코딩 개발 전 과정 보고서','KTitle'),Spacer(1,35),p('제출자: [XX반] 이름(전화번호 뒤 4자리)', 'KBody'),p('GitHub Public Repository: 업로드 후 실제 URL로 교체', 'KBody'),PageBreak()]
story += [p('1. 요구사항 분석','KHead'),p('목표는 사용자가 중고 상품을 안전하게 등록·검색·조회하고 판매자와 소통하며, 플랫폼이 악성 사용자와 상품을 통제하는 웹 서비스이다. 비기능 요구사항은 보안, 데이터 무결성, 사용성, 유지보수성으로 정했다.'),table([['요구사항','구현'],['가입·로그인','중복 방지, 강한 비밀번호 정책, scrypt 해시'],['상품','등록·검색·상세 조회·거래 완료'],['소통','판매자와 1:1 메시지'],['악성 대상','신고 사유, 중복 신고 방지, 3건 시 자동 차단'],['송금','잔액 기반 원 단위 송금과 내역'],['관리','사용자·상품 상태 변경, 신고 조회']],[45*mm,125*mm]),p('2. 시스템 설계','KHead'),p('Flask 서버와 SQLite 데이터베이스를 사용했다. users, products, messages, reports, transfers 테이블을 분리했다. 상품은 판매자를 외래 키로 참조하고, 신고는 신고자·대상 조합을 유일하게 해 중복 신고를 차단한다.'),p('권한은 URL이나 화면이 아니라 서버에서 판단한다. 일반 사용자는 본인 상품만 완료 처리할 수 있고, 관리자만 전체 상태를 바꿀 수 있다. 송금은 즉시 트랜잭션 안에서 잔액 조건부 차감, 수취인 증가, 내역 기록을 원자적으로 처리한다.'),p('3. 구현','KHead'),p('app.py에 인증, 권한, 입력 검증, 속도 제한, DB 초기화를 구현하고 templates/에 화면을 분리했다. README.md에 환경 설정·실행·GitHub 공개 저장소 업로드 절차를 작성했다.'),PageBreak(),p('4. 보안 약점과 개선','KHead'),table([['위험','변경 내용'],['비밀번호 노출','평문 대신 scrypt 해시 저장'],['SQL Injection','문자열 결합 대신 전 쿼리 매개변수 바인딩'],['Stored XSS','Jinja 자동 이스케이프와 회귀 테스트'],['CSRF','모든 상태 변경 폼에 CSRF 토큰'],['IDOR','상품 소유자와 관리자 역할을 서버에서 확인'],['무차별 대입/스팸','로그인·가입·메시지·신고·송금 속도 제한'],['잔액 경쟁 상태','정수 금액, 조건부 UPDATE, BEGIN IMMEDIATE'],['중복 신고','DB 복합 UNIQUE 제약']],[45*mm,125*mm]),p('5. 체크리스트와 테스트','KHead'),p('자동 테스트는 약한 비밀번호 거부, 상품 제목의 XSS 이스케이프, 타인의 상품 완료 처리(IDOR) 차단, 잔액 초과 송금 차단을 검증했고 모두 통과했다. 추가 수동 점검으로 CSRF 토큰 없는 POST의 400 응답, 일반 계정의 관리자 URL 403 응답, 3회 신고 후 자동 차단을 확인한다.'),p('6. 유지보수 계획','KHead'),p('의존성 보안 업데이트를 월 1회 확인하고, 로그인 실패·신고·송금 이상 징후를 검토한다. 비밀키와 DB는 Git에 올리지 않으며 백업을 암호화한다. 실제 배포에서는 HTTPS, COOKIE_SECURE=1, 운영 WSGI 서버, 환경 변수 기반 비밀키를 적용한다.'),p('7. AI 활용','KHead'),p('Codex를 활용해 요구사항 구조화, Flask 보안 설계 초안, 테스트 케이스와 문서 초안을 생성했다. 생성물을 그대로 신뢰하지 않고 슬라이드 요구사항과 코드 검토, 자동 테스트로 재검증했다.')]
doc=SimpleDocTemplate(str(OUT/'[WHS][secure-coding][XX반]이름(1234).pdf'),pagesize=A4,rightMargin=20*mm,leftMargin=20*mm,topMargin=18*mm,bottomMargin=18*mm,title='Tiny Second-hand Shopping Platform Report')
doc.build(story)
print(OUT)
