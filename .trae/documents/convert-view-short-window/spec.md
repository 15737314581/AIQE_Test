# 规格：工作空间 convert 视图矮窗口塌陷修复

## 1. 问题

在「宽屏 + 矮窗口」下，工作空间的 convert 视图（接口文档 `apidoc`、API 用例 `apitest`、UI 用例 `uitest`）内容区高度被压缩为 0，页面表现为完全空白，且内外都没有滚动条，内容不可访问。

实测数据（Playwright，项目「API项目-读书屋」）：

| 视口 | `.content` | `.fm-preview` | `.fm-convert` / `.fm-case-layout` |
| --- | --- | --- | --- |
| 1280×900 | 790/790 | 543/543 | 340（正常） |
| 1400×700 | 590/590 | 381 | 127（几乎不可用） |
| 1400×620 | 510/510 | 301 | 47 |
| 1400×520 | 410/410 | 201 | 0（内容高 1571，完全不可见） |

宽度 ≤1100px 时不存在该问题（走窄屏兜底，`.fm-preview` 260px 且有内滚）。

### 1.1 修复后实测

| 视口 | `.content` | `.fm-convert` | 内层 |
| --- | --- | --- | --- |
| 1400×520（接口文档） | 410/1099（外层可滚） | 420/420 | `.fm-api__body` 365/2110 内滚 |
| 1400×520（API 用例） | 410/1132（外层可滚） | 420/420 | `.fm-case-layout` 369，列表 293/296、详情 369/1571 内滚 |
| 1400×700 | 590/1132 | 420 | 正常 |
| 1400×800 | 690/690 | 278（填充式，未触发兜底） | 正常 |
| 1280×900 | 790/790 | 340（与修复前一致） | 正常 |
| 1024×480 | 370/500 | 1919 自然高，`.fm-preview` 260 内滚（窄屏规则不变） | 正常 |


## 2. 根因

- convert 视图采用填充式布局：[pages.css L2909-L2925](../../../aiqe/web/src/styles/pages.css) 的 `.fm-preview:has(.fm-convert-wrap)`、`.fm-viewer`、`.fm-viewer__body` 全链路 `flex:1` + `min-height:0`，窗口变矮时被逐级压缩。
- [pages.css L2972-L2978](../../../aiqe/web/src/styles/pages.css) 的 `.fm-case-layout { flex:1; min-height:0 }` 与 `.fm-api__body` 在压缩到 0 后无法提供滚动。
- 现有兜底只覆盖两个维度：窄屏 `@media (max-width:1100px)`（[L3429-L3467](../../../aiqe/web/src/styles/pages.css)）与代码预览 `.fm-code` 的高度兜底（[L4625-L4670](../../../aiqe/web/src/styles/pages.css)）；宽屏 + 矮高度这一组合没有兜底。

## 3. 目标

1. 宽屏（≥1101px）且视口高度 ≤760px 时，convert 视图改回「自然高度 + 外层滚动」，内容框保留内部滚动，形成两层滑动，内容框可被外层滚动完整露出。
2. 正常尺寸（高度 >760px）保持现有填充式布局，视觉不变。
3. 窄屏（≤1100px）行为不变。
4. 只影响 convert 视图（`apidoc` / `apitest` / `uitest` / `mindmap`），不影响代码、Markdown、图片等其它预览。

## 4. 方案

### 4.1 唯一改动文件

`aiqe/web/src/styles/pages.css`：在文件末尾（现有 `.fm-code` 兜底块之后，约 L4670 之后）新增一个媒体查询块。

### 4.2 新增样式

```css
/* 宽屏但窗口很矮时，convert 视图改回自然高度：外层页面滚动负责把内容框完整露出，
   内容框内部保留自己的分栏滚动，避免各栏被压缩到 0 */
@media (max-height: 760px) and (min-width: 1101px) {
  .content:has(.fm-convert-wrap) {
    display: block;
  }

  .page--ws:has(.fm-convert-wrap),
  .page--ws:has(.fm-convert-wrap) > .panel {
    display: block;
  }

  .page--ws:has(.fm-convert-wrap) .fm-body {
    grid-template-rows: auto;
    min-height: 0;
  }

  .page--ws:has(.fm-convert-wrap) .fm-tree {
    max-height: 320px;
  }

  .page--ws:has(.fm-convert-wrap) .fm-preview {
    display: block;
    overflow: visible;
  }

  .page--ws:has(.fm-convert-wrap) .fm-preview > .fm-viewer {
    display: block;
    min-height: 0;
    overflow: visible;
  }

  .page--ws:has(.fm-convert-wrap) .fm-viewer__body {
    flex: none;
    min-height: 0;
    overflow: visible;
  }

  .fm-convert-wrap {
    height: auto;
  }

  .fm-convert {
    height: 60vh;
    min-height: 420px;
  }
}
```

### 4.3 设计说明（为什么这样够用）

- 外层：`.content` / `.page--ws` / `.panel` / `.fm-body` 改为块级流，页面高度由内容决定，`.content` 恢复滚动，文件树与预览依次排列。
- 内层：`.fm-convert` 保留 `display:flex; flex-direction:column`，仅把高度从 `100%` 改为 `60vh`（下限 420px）。其子级 `.fm-api__body`、`.fm-case-list`、`.fm-case-detail` 本身已具备 `flex:1; min-height:0; overflow:auto`，因此分栏与内滚逻辑完全复用，不会塌陷。
- `.fm-tree` 限高 320px，与代码预览兜底保持一致，避免树过长把预览推到首屏之外。
- 通过 `:has(.fm-convert-wrap)` 限定作用域，其它预览类型不受影响。

## 5. 验证

1. `cd web && npm run build` 通过。
2. Playwright（项目「API项目-读书屋」）在 1400×520：
   - 打开 `AI-接口管理/20260917-170517/005_POST_user_login.md`，断言 `.fm-convert` 高度 ≥420、`.content.scrollHeight > clientHeight`、内容可见（截图人工确认）。
   - 打开 `AI-测试用例/20260917-170517/POST_user_login_测试用例.md`，断言 `.fm-case-layout` 高度 ≥300、左侧用例列表与右侧详情各自可滚。
3. 1400×700、1400×760、1400×800、1280×900 复测：760 及以下使用新布局，800 及以上保持原填充式布局。
4. 1024×480 复测：convert 视图仍走窄屏兜底，内容可见，无回归。
5. 打开 `.md`（vditor）、`.yaml`（代码预览）：布局与本次修复前一致。

## 6. 范围外

- Markdown 编辑区在 1400×520 仅 149px、流程编排编辑态左右面板 216px 等「可滚动但拥挤」的次要问题，本轮不处理。
- 不做任何组件结构、JS 逻辑或接口改动。

## 7. 影响面与风险

- 仅新增一段 CSS 媒体查询，选择器均以 `:has(.fm-convert-wrap)` 限定，回归面小。
- 风险：元素高度从填充改为自然流后，`.content` 会出现滚动条，与用户在正常尺寸下的观感不同；该行为与已有的 `.fm-code` 兜底一致，属于预期。
