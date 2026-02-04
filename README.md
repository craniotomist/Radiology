# 🏥 Radiology Tips Organizer

영상의학과 판독 팁을 체계적으로 정리하고 Notion에 연동하는 프로그램입니다.

## 주요 기능

- **자동 분류**: 마구잡이로 입력한 팁을 Subspecialty + Disease Entity로 자동 분류
- **AI 지원**: Claude/OpenAI API를 사용한 고급 분류 (선택사항)
- **Notion 연동**: 분류된 팁을 Notion 데이터베이스로 자동 동기화
- **로컬 저장**: SQLite로 오프라인에서도 사용 가능

## Subspecialty 분류

| 코드 | 한글명 | 설명 |
|------|--------|------|
| `chest` | 흉부 | 폐, 기관지, 종격동, 흉막 |
| `abdomen` | 복부 | 간, 담도, 췌장, 비장, 소화관 |
| `neuro` | 신경 | 뇌, 척수, 척추 |
| `msk` | 근골격 | 뼈, 관절, 근육, 인대 |
| `breast` | 유방 | 유방 영상 |
| `head_neck` | 두경부 | 갑상선, 침샘, 인두, 후두 |
| `pediatric` | 소아 | 소아 영상 |
| `emergency` | 응급 | 외상, 급성복증 |
| `intervention` | 인터벤션 | 중재적 시술 |
| `nuclear` | 핵의학 | PET, SPECT, 스캔 |
| `cardiac` | 심장 | 심장 영상 |
| `genitourinary` | 비뇨생식기 | 신장, 방광, 전립선 |

## 설치

```bash
# 저장소 클론
git clone <repository-url>
cd Radiology

# 가상환경 생성 및 활성화
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate  # Windows

# 설치
pip install -e .
```

## 설정

### 1. 환경변수 설정

```bash
cp .env.example .env
# .env 파일 편집
```

### 2. Notion Integration 설정

1. [Notion Integrations](https://www.notion.so/my-integrations) 페이지에서 새 Integration 생성
2. 생성된 토큰을 `.env` 파일의 `NOTION_TOKEN`에 입력
3. Notion에서 팁을 저장할 페이지 생성
4. 해당 페이지에서 Integration 연결 (페이지 우상단 ••• → Connections → Integration 선택)
5. 페이지 URL에서 ID 추출하여 `NOTION_PARENT_PAGE_ID`에 입력

### 3. AI 분류 설정 (선택사항)

더 정확한 분류를 위해 AI API 키 설정:

```bash
# Claude API (권장)
ANTHROPIC_API_KEY=sk-ant-xxxxx

# 또는 OpenAI API
OPENAI_API_KEY=sk-xxxxx
```

## 사용법

### 대화형 모드 (권장)

```bash
radtip interactive
```

판독하면서 팁을 바로바로 입력하고 자동 분류됩니다.

### 팁 추가

```bash
# 기본 추가 (자동 분류)
radtip add "폐암 CT에서 spiculation이 있으면 악성 가능성 높다"

# AI 분류 사용
radtip add --ai "간 MRI에서 hepatobiliary phase에서 defect 보이면 HCC 의심"

# 직접 분류 지정
radtip add --subspecialty chest --disease lung_cancer "air bronchogram은 BAC에서 흔함"

# Notion에 바로 동기화
radtip add --sync "담석 US에서 WES sign 보이면 거의 확실"
```

### 팁 조회

```bash
# 전체 목록
radtip list

# Subspecialty별 필터
radtip list --subspecialty chest

# Disease별 필터
radtip list --subspecialty abdomen --disease hcc

# 상세 조회
radtip show 1
```

### 검색

```bash
radtip search "폐암"
radtip search "MRI"
```

### 통계

```bash
radtip stats
```

### Notion 동기화

```bash
# 미동기화 팁만 동기화
radtip sync

# 모든 팁 동기화
radtip sync --all

# 특정 팁만 동기화
radtip sync --id 5
```

### 내보내기/가져오기

```bash
# JSON으로 내보내기
radtip export tips_backup.json

# JSON에서 가져오기
radtip import tips_backup.json
```

### 기타

```bash
# Subspecialty 목록
radtip subspecialties

# 특정 subspecialty의 disease 목록
radtip diseases chest
```

## Notion 구조

프로그램이 자동으로 생성하는 Notion 구조:

```
📁 상위 페이지 (NOTION_PARENT_PAGE_ID)
├── 📚 흉부 (chest)          ← Database
│   ├── 폐암 팁 1            ← Page
│   ├── 폐암 팁 2
│   └── 결핵 팁 1
├── 📚 복부 (abdomen)        ← Database
│   ├── HCC 팁 1
│   └── 담석 팁 1
├── 📚 신경 (neuro)          ← Database
└── ...
```

각 데이터베이스에는 다음 속성이 있습니다:
- **Title**: 팁 요약
- **Disease Entity**: 질환 분류 (Select)
- **Modality**: 영상 기법 (Select)
- **Tags**: 추가 태그 (Multi-select)
- **Confidence**: 분류 신뢰도 (Number)
- **Source**: 출처 (Text)
- **Created**: 생성일 (Date)

## 데이터 저장 위치

- **로컬 DB**: `~/.radiology_tips/tips.db` (SQLite)
- 필요시 이 파일을 백업하면 모든 팁이 보존됩니다.

## 예시

```bash
# 판독하면서 팁 입력
$ radtip interactive

💡 새 팁 입력: 간 dynamic CT에서 arterial enhancement 후 washout 보이면 HCC 진단 기준

✓ 분류: 복부 > hcc
  신뢰도: 95%
  Modality: CT

저장하시겠습니까? [Y/n]: y
✓ 저장 완료! (ID: 1)

💡 새 팁 입력: 폐결절 follow-up에서 VDT 400일 이상이면 benign 가능성

✓ 분류: 흉부 > lung_nodule
  신뢰도: 85%
  Modality: CT

저장하시겠습니까? [Y/n]: y
✓ 저장 완료! (ID: 2)
```

## 라이선스

MIT License
