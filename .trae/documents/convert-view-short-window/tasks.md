# 任务清单：工作空间 convert 视图矮窗口塌陷修复

> 依赖规格：`spec.md`（同目录）。改动文件仅 `aiqe/web/src/styles/pages.css`。

## T1 新增矮窗口兜底样式

- [x] 在 `aiqe/web/src/styles/pages.css` 末尾（现有 `@media (max-height: 700px), (max-height: 900px) and (max-width: 1100px)` 块之后）追加：
  `@media (max-height: 760px) and (min-width: 1101px)` 媒体查询，内容按 `spec.md` 4.2 逐条写入。
- [x] 选择器核对：`.content:has(.fm-convert-wrap)`、`.page--ws:has(.fm-convert-wrap)`、
  `.page--ws:has(.fm-convert-wrap) > .panel`、`.page--ws:has(.fm-convert-wrap) .fm-body`、
  `.page--ws:has(.fm-convert-wrap) .fm-tree`、`.page--ws:has(.fm-convert-wrap) .fm-preview`、
  `.page--ws:has(.fm-convert-wrap) .fm-preview > .fm-viewer`、
  `.page--ws:has(.fm-convert-wrap) .fm-viewer__body`、`.fm-convert-wrap`、`.fm-convert`。
- [x] `.fm-convert` 使用 `height: 60vh; min-height: 420px;`，不要改其 `display` / `flex-direction`。

验收：样式文件保存后 `npm run build` 通过，无 PostCSS 报错。

## T2 浏览器验证（宽屏矮窗口）

- [x] 启动前端（5175）与后端（8000），`localStorage` 设置当前项目为「API项目-读书屋」（id=3）。
- [x] 1400×520 打开 `AI-接口管理/20260917-170517/005_POST_user_login.md`：
  `.fm-convert` clientHeight ≥ 420，`.content` scrollHeight > clientHeight，正文可见。
- [x] 1400×520 打开 `AI-测试用例/20260917-170517/POST_user_login_测试用例.md`：
  `.fm-case-layout` clientHeight ≥ 300，左右两栏可见且可各自滚动。
- [x] 1400×620 / 1400×700：内容不再塌陷。
- [x] 1400×800、1280×900：布局与修复前一致（填充式，页面不外滚）。

## T3 回归验证

- [x] 1024×480：convert 视图走窄屏规则，内容可见。
- [x] 1024×480 与 1400×520：打开 `.md`（vditor）与 `.yaml`（代码预览），布局无变化。
- [x] 探针页面 `/workspace/dashboard`、`/project/center`、`/dynfunc/manage`、`/system/users` 无异常。

## T4 收尾

- [x] 更新规格中的实测表格（如数值与预期不同，记录实际值）。
- [x] 汇报改动文件与验证结论；不提交 git（用户未要求）。
