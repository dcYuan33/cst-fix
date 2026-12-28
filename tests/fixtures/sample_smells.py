"""测试样例文件：集中覆盖 CSF001-CSF006 六条规则及行内注释保留场景。"""


def check_values(x, flag):
    # 行内注释应当在自动修复后完整保留
    if x == None:  # 触发 CSF001
        return False
    if x != None:  # 触发 CSF001
        pass  # 触发 CSF005（非空块）
        if flag == True:  # 触发 CSF002
            return True
    return flag != False  # 触发 CSF002


def append_item(item, bucket=[]):  # 触发 CSF004
    """把元素追加到列表中。"""
    bucket.append(item)
    return bucket


def safe_parse(raw):
    try:
        return int(raw)
    except:  # 触发 CSF003
        return 0


def deeply_nested(a, b, c, d, e):  # 触发 CSF006（嵌套深度 > 4）
    if a:
        for i in range(b):
            while c > 0:
                try:
                    with open("dummy.txt") as f:
                        if d and e:
                            return f.read(), i
                except ValueError:
                    return None
                c -= 1
    return None
