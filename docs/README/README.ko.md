# ZERO Sievert Better Translation

<p align="center">
  <img src="https://cdn.cloudflare.steamstatic.com/steam/apps/1782120/capsule_616x353.jpg">
</p>

ZERO Sievert의 공식 번역을 개선하는 커뮤니티 제작 모드입니다.

게임 내에서 누락된 텍스트를 추가하고, 오역이나 어색한 표현을 수정합니다.

## 설치

[nightly 릴리스](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly)에서
`better-trans.zip`을 다운로드하세요.
하나의 패키지에 중국어 간체·번체, 일본어, 한국어가 모두 포함되어 있습니다.
릴리스 패키지를 설치할 때는 Python이나 just가 필요하지 않습니다.

1. ZERO Sievert를 종료하고 `better-trans.zip`의 압축을 풉니다.
2. 게임 설치 폴더를 엽니다. Steam에서는 **관리 → 로컬 파일 보기**로 열 수 있습니다.
3. 압축을 푼 `mods` 폴더를 `ZERO Sievert.exe`와 같은 폴더에 복사합니다.
   `mods` 폴더가 이미 있다면 두 폴더의 내용을 합치세요.
4. 게임을 실행하고 모드 설정에서 이름이 **Better Trans**로 시작하는 모드를 활성화합니다.
5. 언어 설정에서 **中文（简体）**, **中文（繁体）**, **日本語**, **한국어** 중 하나를
   선택하거나 다시 선택해 텍스트를 새로 불러옵니다.

업데이트할 때는 게임을 종료하고 새 패키지의 `mods/BetterTrans/` 폴더로 기존 폴더를 교체하세요.
모드를 활성화, 비활성화 또는 업데이트한 뒤에는 언어를 다시 선택하세요.
삭제할 때는 먼저 영어 등의 공식 언어로 전환한 다음, 게임을 종료하고 `mods/BetterTrans/` 폴더를 삭제하세요.

## 번역 참여

번역 오류, 누락 또는 어색한 표현을 발견했다면 관련 문장과 위치를 함께 적어
[Issue](https://github.com/dec32/zero-sievert-better-translation/issues)에 제보해 주세요.

번역에 직접 참여하려면 프로젝트의
[번역 워크플로](../../.agents/skills/translate/SKILL.md)를 참고하세요.
LLM Agent를 사용한 번역도 지원합니다.

도구 체인을 수동으로 사용하려면 다음이 필요합니다.

- Python 3.9 이상
- [just](https://github.com/casey/just)
- ZERO Sievert 본편

`.env` 파일에 다음 환경 변수를 설정합니다.

- `TARGET_LANG`: `korean`
- `GAME_DIR`: 게임 설치 폴더

주요 명령은 다음과 같습니다.

```sh
just sync       # 게임 본편에서 공식 번역을 동기화합니다
just build      # 릴리스 패키지를 빌드합니다
just install    # 빌드한 뒤 로컬 게임에 설치합니다
```

공식 번역 파일은 `vanilla/languages/{TARGET_LANG}`에 저장되며 수정하지 않습니다.
번역 작업 파일은 `patch/{TARGET_LANG}`에 있습니다.
기존 번역 수정은 `fix.csv`, 누락된 번역 추가는 `fill.csv`에 기록합니다.
