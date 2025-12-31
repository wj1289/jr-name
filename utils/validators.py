"""
数据验证工具函数
"""

import re


def validate_email(email):
    """
    验证邮箱格式
    """
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_phone(phone):
    """
    验证手机号格式（11位数字）
    """
    pattern = r'^1[3-9]\d{9}$'
    return re.match(pattern, phone) is not None


def validate_id_card(id_card):
    """
    验证身份证号格式（15位或18位）
    """
    pattern = r'^(\d{15}|\d{17}[\dXx])$'
    if not re.match(pattern, id_card):
        return False

    # 简单校验（更严格的校验需要计算校验位）
    if len(id_card) == 18:
        # 验证校验码
        factors = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
        checksum_map = ['1', '0', 'X', '9', '8', '7', '6', '5', '4', '3', '2']

        try:
            checksum = 0
            for i in range(17):
                checksum += int(id_card[i]) * factors[i]

            checksum = checksum_map[checksum % 11]
            return checksum == id_card[17].upper()
        except:
            return False

    return True


def validate_card_number(card_number):
    """
    验证银行卡号格式（16-19位数字）
    """
    pattern = r'^\d{16,19}$'
    return re.match(pattern, card_number) is not None


def validate_amount(amount):
    """
    验证金额格式
    """
    try:
        amount_float = float(amount)
        return amount_float > 0
    except:
        return False