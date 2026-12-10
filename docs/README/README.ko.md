# ZERO Sievert Better Translation

<p align="center">
  <img src="../../asset/icon.svg" alt="Better Trans icon" width="256" height="256">
</p>

<div align="center">

  [English](../../README.md) | 
  [日本語](README.ja.md) | 
  한국어 | 
  [简体中文](README.zh-CN.md) | 
  [繁體中文](README.zh-TW.md)

</div>

ZERO Sievert의 공식 번역을 개선하는 커뮤니티 제작 모드입니다.

게임 내에서 누락된 텍스트를 추가하고, 오역이나 어색한 표현을 수정합니다.

## 설치

아래 두 가지 방법 중 **하나만 선택**하세요. 두 방법을 모두 사용할 필요는 없습니다.

### Steam 창작마당

Steam 창작마당에서 구독하고 다운로드가 완료될 때까지 기다리세요.

[![Steam 창작마당에서 구독](../../asset/steam-workshop-subscribe.svg)](https://steamcommunity.com/sharedfiles/filedetails/?id=3852382163)

1. 게임을 실행하고 모드 설정에서 **BetterTrans**를 활성화합니다.
2. 언어 설정에서 **한국어**를 선택하거나 다시 선택하여 텍스트를 새로 불러옵니다.

### 수동 설치

GitHub Releases에서 `better-trans.zip`을 다운로드하세요.

[![GitHub에서 다운로드](../../asset/github-release-download.svg)](https://github.com/dec32/zero-sievert-better-translation/releases/tag/nightly)

다음 순서로 모드를 설치하세요.

1. ZERO Sievert를 종료하고 `better-trans.zip`의 압축을 풉니다.
2. 게임 설치 폴더를 엽니다. Steam에서는 **관리 → 로컬 파일 보기**로 열 수 있습니다.
3. 압축을 푼 `mods` 폴더를 `ZERO Sievert.exe`와 같은 폴더에 복사합니다.
   `mods` 폴더가 이미 있다면 두 폴더의 내용을 합치세요.
4. 게임을 실행하고 모드 설정에서 **BetterTrans**를 활성화합니다.
5. 언어 설정에서 **한국어**를 선택하거나 다시 선택합니다.

## 함께 보기

- [Better Fonts](https://github.com/dec32/zero-sievert-better-fonts) — ZERO Sievert의 기본 픽셀 글꼴을 깔끔한 산세리프 글꼴로 교체하여 글자를 더 읽기 쉽게 만드는 모드.

## 번역 참여

번역 오류, 누락 또는 어색한 표현을 발견했다면 관련 문장과 위치를 함께 적어
[Issue](https://github.com/dec32/zero-sievert-better-translation/issues)에 제보해 주세요.

번역에 직접 참여하려면 프로젝트의
[번역 워크플로](../../.agents/skills/translate/SKILL.md)를 참고하세요.
LLM Agent를 사용한 번역도 지원합니다.

### 환경 준비

작업을 시작하기 전에 다음을 준비하세요.

- ZERO Sievert 본편
- Python 3.11 이상
- [just](https://github.com/casey/just)

`.env` 파일에 다음 환경 변수를 설정합니다.

- `TARGET_LANG`: `korean`
- `GAME_DIR`: 게임 설치 폴더

### LLM으로 번역하기

프로젝트에는 [translate](../../.agents/skills/translate/SKILL.md) 스킬이 내장되어 있습니다. LLM 에이전트를 사용할 때는 이 스킬에 따라 번역 작업을 진행하세요.

### 도구 체인 사용법

도구 체인의 진입점은 `justfile`에 정의되어 있습니다. 주요 명령은 다음과 같습니다.

```sh
just sync       # 게임 본편에서 공식 번역을 동기화합니다
just build      # 릴리스 패키지를 빌드합니다
just install    # 빌드한 뒤 로컬 게임에 설치합니다
```

공식 번역 파일은 `vanilla/languages/{TARGET_LANG}`에 저장되며 수정하지 마세요.

번역 작업 파일은 `patch/{TARGET_LANG}`에 있습니다. 기존 번역 수정은 `fix.csv`, 누락된 번역 추가는 `fill.csv`에 기록합니다.

CSV 파일은 `Descriptor,Text` 두 열을 사용합니다. `Descriptor`는 텍스트 항목을 식별하고, `Text`에 해당 번역을 입력합니다.

```csv
Descriptor,Text
item.consumable.cooked_pasta,파스타
item.consumable.pasta,마른 파스타
```

`just build`를 실행하면 도구가 `Descriptor`를 기준으로 두 CSV의 수정 및 추가 내용을 게임 공식 번역에 병합하여 바로 설치할 수 있는 MOD 릴리스 패키지를 생성합니다.
