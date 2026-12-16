# Example Preference Lab 中文快速开始

## 先试一次虚构公告

适用 Python 3.12 或 3.13，不用联网、账号或模型。在可信的源码解压目录运行：

```sh
python -B examples/demo.py CHIRON_DEMO
```

打开新目录里的 `00-start.html`。两条旧示范都将时间地点提前、又同时加了编号。程序选出把这两处改动拆开的一对稿；示例脚本选 A。随后在同项目中复算建议，不必为同一口径再答一次。报告也实际走过改期、证据冲突、别的项目、撤回和迁移。页面展示已有回执，点击链接可以对照原件；不会自动刊发任何公告，也不会弹出真实投票。

## 用工具核对自己的两稿

务必先用可信源码装一个本地便携版，再切换到**任何 Git 仓库之外**的私有工作目录。自己的样稿、回答、数据库、回执和快照都保存在这个私有目录，不与源码一起上传。

```sh
python -B tools/portable.py build . Chiron.pyz
python -B tools/portable.py install Chiron.pyz TRUSTED_SHA256 NEW_INSTALL_DIR
```

把 `TRUSTED_SHA256` 换成你从本地可信构建得到的摘要，或独立核对的已知摘要。把下一组里的安装路径换成自己的真实路径。有空格时使用引号。用演示目录下 `originals/` 的 JSON 看字段，再为自己的私有项目准备文件：标题或正文是原稿，不要求透露姓名；能力范围限于低风险的排版取舍。

```sh
python -B "/absolute/new-install-dir/Chiron.pyz" init profile.json MY_NEW_WORKBOOK
python -B "/absolute/new-install-dir/Chiron.pyz" ingest MY_NEW_WORKBOOK workshop example.json
python -B "/absolute/new-install-dir/Chiron.pyz" advise MY_NEW_WORKBOOK workshop case.json
```

- `profile.json` 声明项目 ID、成对备选稿、几种可解释偏好的模式，以及哪些题总是交由人工。引擎不会自己从正文提取标签或判断事实。没有合理备选或已能用一行固定规则处理时，不必加这套工具。
- `example.json` 记录得到许可的示范，`case.json` 指定这次的项目、备选题、范围、是否标为例外；项目 ID 一致。
- 出现 `ASK` 时，从返回值照抄请求 ID 和问题 ID。可以选 `A`、`B`、`BOTH`（都可）、`NEITHER`（都不行），或 `UNCERTAIN`（不确定）。只对一次特定任务合用时，提前在任务文件里提供命名上下文，答复选择 `--scope context`。仅在授权此工作簿复用时用 `--scope project`。

```sh
python -B "/absolute/new-install-dir/Chiron.pyz" answer MY_NEW_WORKBOOK workshop REQUEST_ID QUESTION_ID A --scope project
python -B "/absolute/new-install-dir/Chiron.pyz" source MY_NEW_WORKBOOK workshop SOURCE_ID
python -B "/absolute/new-install-dir/Chiron.pyz" withdraw MY_NEW_WORKBOOK workshop SOURCE_ID
python -B "/absolute/new-install-dir/Chiron.pyz" verify MY_NEW_WORKBOOK workshop
```

查看或撤回带上下文的录入，在上述 `source` 或 `withdraw` 命令末尾加 `--context CONTEXT_ID`，换成当时约定的上下文 ID；普通项目来源撤回不加。上下文标记只防止误操作，不是身份认证。

首次使用若没有当前有效、获准的二选一示范，工具会直接交还人工，不发起追问。`SUGGEST` 是建议稿，要由人确认。`HUMAN` 表示需要人判断，退出码 0 不代表已有可采用的判断。增改示范后，静置中老问题可能已失效；重新运行 `advise` 读取当前问题，对不上编号时不要重发旧回答。撤回后未来判断不用该证据，但历史仍保留；不应把撤回视为擦除、清洁导出或对外分享许可。迁移时用 `freeze MY_NEW_WORKBOOK workshop NEW_PRIVATE_SNAPSHOT`，再用 `restore NEW_PRIVATE_SNAPSHOT workshop MY_OTHER_NEW_WORKBOOK`，目标须不存在。只撤销便携安装时，保留需要的数据，再移走专用安装目录。

这里只验证可执行的虚构流程，不表示未来真实偏好就能保持稳定或节省返工时间。
