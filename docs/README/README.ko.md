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
just sync       # 공식 데이터를 가져옵니다
just work       # 전체 작업표를 생성하거나 편집을 이어갑니다
just check      # 작업표를 검사합니다
just patch      # 작업표를 확정하고 번역 차이를 저장합니다
just build      # 공식 데이터와 저장된 패치로 패키지를 빌드합니다
just install    # mods와 vm/mods 양쪽에 설치합니다
just uninstall  # 두 위치의 로컬 설치를 제거합니다
```

`work/{TARGET_LANG}/work.csv`의 `patched` 열에서 번역을 편집하고 `note` 열에 의견을 적습니다. 작업표는 Git에 추적되지 않습니다. `just patch`는 번역 차이와 의견을 `patch/{TARGET_LANG}/fix.csv`와 `fill.csv`에 저장합니다. 자세한 내용은 [번역 스킬](../../.agents/skills/translate/SKILL.md)을 참고하세요.
