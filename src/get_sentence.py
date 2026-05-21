import json
import random
import re

def get_random_sentence(file_path):
    # 1. 加载一个文件为json数组
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    if not data:
        return None
        
    # 2. 从json数组中随机选择一项
    selected_item = random.choice(data)
    
    title = selected_item.get("title", "")
    author = selected_item.get("author", "")
    content = selected_item.get("content", "")
    
    # 将字符串按照“|”或者"。"切割为数组，保留句号
    # 先将分隔符替换为带有特定标识的字符串，以便切分时保留句号
    content = content.replace('|', '[SPLIT]').replace('。', '。[SPLIT]')
    sentences = [s for s in content.split('[SPLIT]') if s.strip()]
    
    if not sentences:
        return {
            "title": title,
            "author": author,
            "sentence": ""
        }
        
    # 从数组中随机选择一项
    selected_sentence = random.choice(sentences)
    
    # 稍微处理: 如果其中出现了","并且这个逗号后面没有空格，则加一个空格 (中文"，"不处理)
    # 使用正则表达式 (?! ) 表示后面不跟着空格
    final_sentence = re.sub(r',(?! )', ', ', selected_sentence)
    
    # 3. 输出title, author, sentence三个字段
    return {
        "title": title,
        "author": author,
        "sentence": final_sentence
    }

if __name__ == "__main__":
    # 文件路径用占位符
    file_path = "../resource/content_list.json"
    
    try:
        result = get_random_sentence(file_path)
        print("Title:", result["title"])
        print("Author:", result["author"])
        print("Sentence:", result["sentence"])
    except FileNotFoundError:
        print(f"File {file_path} not found. Please provide a valid JSON file.")

