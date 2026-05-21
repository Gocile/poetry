# Poetry
**随机获取一句中小学课标诗词**

*内容本质上来自大模型，因此会出现事实性错误、格式错误、不全面等问题，欢迎提issue*

## 快速开始
运行 [get_sentence.py](src/get_sentence.py) 即可。

本项目没有提供部署为服务等使用途径，如果要嵌入网页等可以复制 [content_list.json](resource/content_list.json) 到你的项目里，根据 [get_sentence.py](src/get_sentence.py) 自行实现读取与解析。

## 需求产生与其余实现路径
设计博客网页的时候，希望每次打开页面都能随机展示一句诗词。

一开始打算用 [一言](https://hitokoto.cn/) 的api实现，但延迟影响用户体验，于是转向本地实现。

考虑使用 [chinese-poetry](https://github.com/chinese-poetry/chinese-poetry) 这个项目提供的诗词，但量太大。

还想过使用 [一言开源的语句库](https://github.com/hitokoto-osc/sentences-bundle) ,我也忘了当时为什么放弃这个路径，现在来看这个库的质量很高，后续可能会换用它。

## 实际采用的实现方法
1. 用 gemini 获取从一年级到高三的教材收录的诗词曲古文的 [标题列表文件](resource/name_list.md)
2. 用 [get_content_list.py](src/get_content_list.py) 根据标题分批调用大模型 api 获取特定格式的 json 元素，拼接成 [正文列表文件](resource/content_list.json)
3. 随机从 [正文列表文件](resource/content_list.json) 中选取一个元素，再将 content 分割成语句组成的数组，从中选取一句话

## 实现中遇到的问题
1. 部分现代诗的一句话太长了，于是剔除了一些现代诗
2. 问号、叹号等具有多义性，有时等同句号作为一句话的末尾，有时等同逗号（如“岂不罹凝寒？松柏有本性”），解决方法是用 agent 在前一种情况中的问号和叹号后面加上“|”作为分隔符
3. 没考虑到用api调用的大模型没有搜索能力，因此结果质量较差，目前只修改了随机调用过程中遇到的一些事实性错误和标点缺失，只能先跑起来再说了