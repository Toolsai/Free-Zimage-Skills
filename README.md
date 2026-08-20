# Z-Image 圖片生成工具 (Antigravity Skill)

這是一個基於 **Z-Image** 模型的圖片生成工具。它預設使用 ModelScope，也可選擇 Atlas Cloud，在終端機 (Terminal) 輸入簡單的指令即可生成高品質 AI 圖片。

## 🌟 功能特點
- **高品質生成**：使用阿里雲開發的 Z-Image 模型，支持中英文提示詞。
- **雙 Provider**：保留 ModelScope 預設流程，並提供可選的 Atlas Cloud 整合。
- **異步處理**：提交一次生成任務，再以有界輪詢取得結果。
- **安全配置**：從環境變數或未追蹤的 `.env` 讀取 API Key，不需要寫入程式碼。

## 🛠️ 安裝與準備

### 1. 安裝環境
確保你的電腦已安裝 Python 3，然後安裝必要的套件：
```bash
pip install requests python-dotenv
```

### 2. 獲取 API Key

使用預設 ModelScope provider：

1. 註冊並登入 [ModelScope 魔搭社區](https://modelscope.cn/)。
2. 在「個人中心」獲取你的 API Key。
3. **重要**：請確保你的 ModelScope 帳號已綁定「阿里雲帳號」，否則 API 會返回認證錯誤。

使用 Atlas Cloud provider：取得 Atlas Cloud API Key，模型固定為 `z-image/turbo`。

### 3. 設定 API Key

在 `scripts/` 資料夾下建立 `.env`，或在 shell 中設定對應的環境變數。不要把真實 Key 寫入程式碼或提交到版本庫。

```text
MODELSCOPE_API_TOKEN="你的 ModelScope Key"
ATLASCLOUD_API_KEY="你的 Atlas Cloud Key"
```

## 🚀 使用方法

在終端機輸入以下指令：

```bash
python3 scripts/generate_zimage.py "一隻正在宇宙中漫步的可愛金色貓咪，4k畫質，精緻細節"
```

改用 Atlas Cloud：

```bash
python3 scripts/generate_zimage.py "一隻正在宇宙中漫步的可愛金色貓咪" --provider atlas
```

### 常用參數：
- `--output` 或 `-o`: 指定輸出的路徑與檔名（預設為自動生成）。
- `--size` 或 `-s`: 指定圖片尺寸（預設 1024x1024）。
- `--provider`: 選擇 `modelscope`（預設）或 `atlas`。
- `--api-key` 或 `-k`: ModelScope 的相容參數；建議改用環境變數。Atlas Key 僅從 `ATLASCLOUD_API_KEY` 讀取。

## 📁 檔案結構
- `SKILL.md`: 供 Antigravity AI Agent 讀取的技能說明文檔。
- `scripts/generate_zimage.py`: 核心 Python 腳本。
- `scripts/.env.example`: 環境變數配置文件範例。

## 📝 授權說明
本項目僅供學習與交流使用。模型版權歸 ModelScope/Alibaba 所有。
