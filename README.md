# SlideTrace

面向中国科学院大学（国科大）《GPU 架构和编程》课程的离线课件问答工具。将课程 PDF 按实际页码整理成可检索文本，经 AnythingLLM 和 Ollama 在本机索引与问答。

SlideTrace 保留 PDF 文字层，并可用 macOS Vision 补充图表标签、代码截图等页面上的文字。生成的文本带有原文件名和页码，方便回到课件核对 CUDA 代码、GPU 架构概念和计算题。

## 准备环境

- 本地课程 PDF、Python 3.10 或更新版本，以及 Poppler 的 `pdftotext`。macOS 可用 `brew install poppler`。
- OCR 使用 macOS Vision，需要能运行 `swiftc`。在 macOS 可通过 `xcode-select --install` 安装命令行工具。
- 安装并启动 [Ollama](https://ollama.com/download) 和 [AnythingLLM Desktop](https://anythingllm.com/desktop)。

## 1. 下载本地模型

~~~sh
ollama pull qwen3:8b
ollama pull qwen3-embedding:0.6b
~~~

首次安装和下载需要联网。模型和索引就绪后，课件问答可通过本机服务运行。

## 2. 生成带页码的课件文本

~~~sh
git clone https://github.com/zijianzhang30/SlideTrace.git
cd SlideTrace
python3 src/prepare_slides.py "/path/to/课程PDF" --output course-import --ocr
~~~

将路径换成存放课程 PDF 的目录。脚本为目录中的每份 PDF 生成一个 UTF-8 文本。OCR 为可选功能，省略 `--ocr` 即可只提取 PDF 文字层。页码从 PDF 阅读器的第 1 页开始计数。

## 3. 创建课程知识库

1. 在 AnythingLLM 的模型设置中，将聊天和嵌入提供方都选为 **Ollama**，本机地址填写 `http://127.0.0.1:11434`。聊天模型选择 `qwen3:8b`，嵌入模型选择 `qwen3-embedding:0.6b`。
2. 创建「GPU 架构和编程」工作区。打开工作区的文档管理，将 `course-import/` 下的文本上传到本地文档库，然后选中它们，点击「移动到工作区」和「保存并嵌入」。
3. 在工作区聊天设置中选择**查询**模式，并填写以下系统提示词。

~~~text
你是国科大《GPU 架构和编程》课程的中文学习助手，仅根据检索到的课件回答。
每条关键结论引用支持原文上方最近的【出处】标记，格式为《原始 PDF 文件名》第 N 页。
下一条【出处】开始即已换页。依据或页码不清楚时，指出缺失的依据。
解释代码时说明线程索引、访存和同步条件。计算题给出公式、代入过程和单位。
涉及 OCR 的图表、公式和截图时，提示核对原页。
~~~

在 16 GB 内存的 Mac 上，可先将 Ollama 聊天上下文设为 8,192 tokens，并把工作区每次使用的上下文片段设为 2。若要减少空闲时的内存占用，可将 Ollama Keep Alive 设为 `No cache`。下一次提问会重新加载聊天模型。

## 试问

> 共享内存发生 bank conflict 需要满足哪些条件？请根据课件简要回答，并引用原始 PDF 页码。

核对答案时，同时检查 AnythingLLM 的来源片段和原始 PDF。OCR 可能漏掉图中的关系、公式符号和代码字符，模型也可能误引相邻页。

代码使用 [MIT 许可证](LICENSE)。请在本地使用你有权使用的课件 PDF。
