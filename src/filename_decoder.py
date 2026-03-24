"""
文件名解码模块 - 解决中文乱码问题
"""
import chardet
import re


def decode_filename(filename: str) -> str:
    """
    智能解码文件名，处理各种编码乱码
    
    Args:
        filename: 原始文件名（可能包含乱码）
    
    Returns:
        解码后的正确中文文件名
    """
    # 如果已经是正常中文，直接返回
    if is_valid_chinese_filename(filename):
        return filename
    
    # 尝试多种编码解码
    encodings_to_try = [
        'gbk', 'gb2312', 'gb18030',
        'utf-8', 'utf-16', 'utf-16-le', 'utf-16-be',
        'cp437', 'cp936', 'cp1252', 'latin1',
        'big5', 'shift_jis', 'euc-jp', 'euc-kr'
    ]
    
    # 首先尝试 chardet 自动检测
    try:
        if isinstance(filename, str):
            # 如果是字符串，先编码为字节
            raw_bytes = filename.encode('latin1', errors='ignore')
        else:
            raw_bytes = filename
        
        detected = chardet.detect(raw_bytes)
        if detected and detected['confidence'] > 0.7:
            encoding = detected['encoding']
            if encoding and encoding.lower() not in ['ascii', 'utf-8']:
                try:
                    decoded = raw_bytes.decode(encoding, errors='ignore')
                    if is_valid_chinese_filename(decoded):
                        return decoded
                except:
                    pass
    except:
        pass
    
    # 手动尝试各种编码
    for encoding in encodings_to_try:
        try:
            if isinstance(filename, str):
                # 如果是字符串，先编码为 latin1（保留字节值）
                raw_bytes = filename.encode('latin1', errors='ignore')
            else:
                raw_bytes = filename
            
            decoded = raw_bytes.decode(encoding, errors='ignore')
            
            # 检查解码结果是否包含中文
            if contains_chinese(decoded) and not has_garbled_chars(decoded):
                return decoded
        except:
            continue
    
    # 如果都失败，返回原始文件名（但清理非法字符）
    return clean_filename(filename)


def is_valid_chinese_filename(filename: str) -> bool:
    """检查文件名是否已经是有效的中文文件名"""
    if not filename:
        return False
    
    # 检查是否包含中文字符
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', filename))
    
    # 检查是否包含明显的乱码特征
    garbled_patterns = [
        r'[\x00-\x1f\x7f-\x9f]',  # 控制字符
        r'Ã[\x80-\xbf]',  # UTF-8 误编码为 Latin1
        r'Â[\x80-\xbf]',
        r'Î[\x80-\xbf]',
        r'Ï[\x80-\xbf]',
        r'Σ[\x80-\xbf]',  # GBK 误编码
        r'µ[\x80-\xbf]',
        r'Ñ[\x80-\xbf]',
        r'ñ[\x80-\xbf]',
        r'¡[\x80-\xbf]',
        r'¢[\x80-\xbf]',
        r'£[\x80-\xbf]',
        r'¤[\x80-\xbf]',
        r'¥[\x80-\xbf]',
        r'¦[\x80-\xbf]',
        r'§[\x80-\xbf]',
        r'¨[\x80-\xbf]',
        r'©[\x80-\xbf]',
        r'ª[\x80-\xbf]',
        r'«[\x80-\xbf]',
        r'¬[\x80-\xbf]',
        r'®[\x80-\xbf]',
        r'¯[\x80-\xbf]',
        r'°[\x80-\xbf]',
        r'±[\x80-\xbf]',
        r'²[\x80-\xbf]',
        r'³[\x80-\xbf]',
        r'´[\x80-\xbf]',
        r'·[\x80-\xbf]',
        r'¸[\x80-\xbf]',
        r'¹[\x80-\xbf]',
        r'º[\x80-\xbf]',
        r'»[\x80-\xbf]',
        r'¼[\x80-\xbf]',
        r'½[\x80-\xbf]',
        r'¾[\x80-\xbf]',
        r'¿[\x80-\xbf]',
        r'À[\x80-\xbf]',
        r'Á[\x80-\xbf]',
        r'Â[\x80-\xbf]',
        r'Ã[\x80-\xbf]',
        r'Ä[\x80-\xbf]',
        r'Å[\x80-\xbf]',
        r'Æ[\x80-\xbf]',
        r'Ç[\x80-\xbf]',
        r'È[\x80-\xbf]',
        r'É[\x80-\xbf]',
        r'Ê[\x80-\xbf]',
        r'Ë[\x80-\xbf]',
        r'Ì[\x80-\xbf]',
        r'Í[\x80-\xbf]',
        r'Î[\x80-\xbf]',
        r'Ï[\x80-\xbf]',
        r'Ð[\x80-\xbf]',
        r'Ñ[\x80-\xbf]',
        r'Ò[\x80-\xbf]',
        r'Ó[\x80-\xbf]',
        r'Ô[\x80-\xbf]',
        r'Õ[\x80-\xbf]',
        r'Ö[\x80-\xbf]',
        r'×[\x80-\xbf]',
        r'Ø[\x80-\xbf]',
        r'Ù[\x80-\xbf]',
        r'Ú[\x80-\xbf]',
        r'Û[\x80-\xbf]',
        r'Ü[\x80-\xbf]',
        r'Ý[\x80-\xbf]',
        r'Þ[\x80-\xbf]',
        r'ß[\x80-\xbf]',
        r'à[\x80-\xbf]',
        r'á[\x80-\xbf]',
        r'â[\x80-\xbf]',
        r'ã[\x80-\xbf]',
        r'ä[\x80-\xbf]',
        r'å[\x80-\xbf]',
        r'æ[\x80-\xbf]',
        r'ç[\x80-\xbf]',
        r'è[\x80-\xbf]',
        r'é[\x80-\xbf]',
        r'ê[\x80-\xbf]',
        r'ë[\x80-\xbf]',
        r'ì[\x80-\xbf]',
        r'í[\x80-\xbf]',
        r'î[\x80-\xbf]',
        r'ï[\x80-\xbf]',
        r'ð[\x80-\xbf]',
        r'ñ[\x80-\xbf]',
        r'ò[\x80-\xbf]',
        r'ó[\x80-\xbf]',
        r'ô[\x80-\xbf]',
        r'õ[\x80-\xbf]',
        r'ö[\x80-\xbf]',
        r'÷[\x80-\xbf]',
        r'ø[\x80-\xbf]',
        r'ù[\x80-\xbf]',
        r'ú[\x80-\xbf]',
        r'û[\x80-\xbf]',
        r'ü[\x80-\xbf]',
        r'ý[\x80-\xbf]',
        r'þ[\x80-\xbf]',
        r'ÿ[\x80-\xbf]',
    ]
    
    garbled_count = sum(len(re.findall(pattern, filename)) for pattern in garbled_patterns)
    
    # 如果有中文且没有明显乱码，认为是有效文件名
    return chinese_chars >= 2 and garbled_count < 3


def contains_chinese(text: str) -> bool:
    """检查文本是否包含中文字符"""
    return bool(re.search(r'[\u4e00-\u9fff]', text))


def has_garbled_chars(text: str) -> bool:
    """检查文本是否包含明显的乱码字符"""
    # 检查常见的乱码模式
    garbled_indicators = [
        'Ã', 'Â', 'Î', 'Ï', 'Σ', 'µ', 'Ñ', 'ñ', '¡', '¢', '£', '¤', '¥',
        '¦', '§', '¨', '©', 'ª', '«', '¬', '®', '¯', '°', '±', '²', '³',
        '´', '·', '¸', '¹', 'º', '»', '¼', '½', '¾', '¿', 'À', 'Á', 'Ä',
        'Å', 'Æ', 'Ç', 'È', 'É', 'Ê', 'Ë', 'Ì', 'Í', 'Ð', 'Ò', 'Ó', 'Ô',
        'Õ', 'Ö', '×', 'Ø', 'Ù', 'Ú', 'Û', 'Ü', 'Ý', 'Þ', 'ß', 'à', 'á',
        'â', 'ã', 'ä', 'å', 'æ', 'ç', 'è', 'é', 'ê', 'ë', 'ì', 'í', 'î',
        'ï', 'ð', 'ò', 'ó', 'ô', 'õ', 'ö', '÷', 'ø', 'ù', 'ú', 'û', 'ü',
        'ý', 'þ', 'ÿ'
    ]
    
    garbled_count = sum(1 for indicator in garbled_indicators if indicator in text)
    return garbled_count > 2


def clean_filename(filename: str) -> str:
    """清理文件名中的非法字符"""
    # 移除或替换非法字符
    illegal_chars = r'[\/*?:"\u003c\u003e|]'
    cleaned = re.sub(illegal_chars, '_', filename)
    
    # 限制长度
    if len(cleaned) > 200:
        name, ext = split_filename(cleaned)
        cleaned = name[:195] + ext
    
    return cleaned


def split_filename(filename: str) -> tuple:
    """分割文件名和扩展名"""
    if '.' in filename:
        idx = filename.rfind('.')
        return filename[:idx], filename[idx:]
    return filename, ''


def decode_batch(filenames: list) -> dict:
    """
    批量解码文件名
    
    Args:
        filenames: 文件名列表
    
    Returns:
        dict: {原始文件名: 解码后的文件名}
    """
    return {name: decode_filename(name) for name in filenames}


# 测试函数
if __name__ == '__main__':
    # 测试用例
    test_cases = [
        "鏂囧瓧鏂囩ǹ1.pdf",
        "瀛﹀巻璇佹槑-楂樺┓.pdf",
        "µ╕»Σ╕¡µ╖▒τ┐╗τíòµ₧ùσ╝ïτÉªµòÖΦé▓τ▒╗τ«ÇσÄå.pdf",
        "ΘâæσÑòµ╢╡ Φï▒Φ»¡ Σ╕¬Σ║║τ«ÇσÄå.pdf",
        "楂樺┓-鍏氬憳璇佹槑.pdf",
        "正常文件名.pdf",
    ]
    
    print("文件名解码测试：")
    for test in test_cases:
        decoded = decode_filename(test)
        print(f"{test} -> {decoded}")
