import json
import pandas as pd

# 读取当前JSON
with open('src/data/personnel-data.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# ========== 固定上月数据：周入离职清零 ==========
def freeze_last_month(item_list, last_month='10月'):
    for item in item_list:
        if item.get('month') == last_month:
            item['weeklyJoinCount'] = 0
            item['weeklyLeaveCount'] = 0

freeze_last_month(data['companyTotal'], last_month='11月')
for org in data['organizations']:
    freeze_last_month(org['monthly'], last_month='11月')
freeze_last_month(data['zxwSubTotal'], last_month='11月')
for dept in data['zxwSubDepartments']:
    freeze_last_month(dept['monthly'], last_month='11月')
    if 'children' in dept:
        for child in dept['children']:
            freeze_last_month(child['monthly'], last_month='11月')
freeze_last_month(data['sjsData']['monthly'], last_month='11月')
print('已固定11月数据（weeklyJoin/Leave清零）')

# 读取底表（已翻月，本月sheet仅含当月数据；年度累计含全年）
df = pd.read_excel('人员数据自动化看板底表.xlsx', sheet_name='总人员')
join_df = pd.read_excel('人员数据自动化看板底表.xlsx', sheet_name='本月入职人员')
leave_df = pd.read_excel('人员数据自动化看板底表.xlsx', sheet_name='本月离职人员')
# 年度累计：用来统计本周（避免翻月时上月末数据从本月sheet丢失）
join_cum = pd.read_excel('人员数据自动化看板底表.xlsx', sheet_name='2026年累计入职')
leave_cum = pd.read_excel('人员数据自动化看板底表.xlsx', sheet_name='2026年累计离职')

join_df['入职日期'] = pd.to_datetime(join_df['入职日期'])
leave_df['离职日期'] = pd.to_datetime(leave_df['离职日期'])
join_cum['入职日期'] = pd.to_datetime(join_cum['入职日期'], errors='coerce')
leave_cum['最后离职日'] = pd.to_datetime(leave_cum['最后离职日'], errors='coerce')

# 组织架构归并：数科中心→职能中台（历史），福鹿事业部+十角兽→福鹿事业部（11月起，原命名"终端"现改回"福鹿事业部"）
for _t in [df, join_df, leave_df, join_cum, leave_cum]:
    if '一级组织' in _t.columns:
        _t['一级组织'] = _t['一级组织'].replace({'数科中心': '职能中台'})
        _t['一级组织'] = _t['一级组织'].replace({'福鹿事业部': '福鹿事业部', '十角兽': '福鹿事业部'})

fulltime = df[df['用工类型'] == '全职']

# 12月累计（只用本月sheet，只统计当月）
join_mon = join_df[(join_df['入职日期'] >= '2026-12-01') & (join_df['入职日期'] <= '2026-12-31')]
leave_mon = leave_df[(leave_df['离职日期'] >= '2026-12-01') & (leave_df['离职日期'] <= '2026-12-31')]

# 本周（合并年度累计+本月sheet，避免翻月丢上月末 or 累计表延迟）
start_week = pd.Timestamp('2026-12-21')
end_week = pd.Timestamp('2026-12-25')
# 入职：年度累计（含11/30） + 本月sheet（含12月新入），按工号去重
wj_cum = join_cum[(join_cum['入职日期'] >= start_week) & (join_cum['入职日期'] <= end_week)].copy()
wj_this = join_df[(join_df['入职日期'] >= start_week) & (join_df['入职日期'] <= end_week)].copy()
# 工号列名可能不同：年度累计是"员工编号"，本月是"工号"
id_col_cum = '员工编号' if '员工编号' in wj_cum.columns else '工号'
id_col_this = '工号' if '工号' in wj_this.columns else '员工编号'
wj_cum['_id'] = wj_cum[id_col_cum]
wj_this['_id'] = wj_this[id_col_this]
weekly_join = pd.concat([wj_cum, wj_this]).drop_duplicates(subset=['_id']).drop(columns=['_id'])

# 离职：年度累计（含11/30） + 本月sheet（含12月新离），统一离职日期列名+按工号去重
wl_cum = leave_cum[(leave_cum['最后离职日'] >= start_week) & (leave_cum['最后离职日'] <= end_week)].copy()
wl_cum = wl_cum.rename(columns={'最后离职日': '离职日期'})
wl_this = leave_df[(leave_df['离职日期'] >= start_week) & (leave_df['离职日期'] <= end_week)].copy()
id_col_cum_l = '员工工号' if '员工工号' in wl_cum.columns else '工号'
id_col_this_l = '员工工号' if '员工工号' in wl_this.columns else '工号'
wl_cum['_id'] = wl_cum[id_col_cum_l]
wl_this['_id'] = wl_this[id_col_this_l]
weekly_leave = pd.concat([wl_cum, wl_this]).drop_duplicates(subset=['_id']).drop(columns=['_id'])

# ========== 更新 updateDate ==========
data['updateDate'] = '2026年12月25日'

# ========== 辅助函数 ==========
def add_or_update_monthly(org_list, month, updates):
    for item in org_list:
        if item['month'] == month:
            item.update(updates)
            return
    # 没有找到，添加新条目
    new_entry = {'month': month}
    new_entry.update(updates)
    org_list.append(new_entry)

def remove_month(item_list, month):
    """删除指定月份条目（用于组织合并后隐藏旧组织）"""
    return [item for item in item_list if item.get('month') != month]

def update_org_monthly(org_name, month, updates):
    for org in data['organizations']:
        if org['name'] == org_name:
            add_or_update_monthly(org['monthly'], month, updates)
            return

def update_zxw_dept(dept_name, month, updates):
    for dept in data['zxwSubDepartments']:
        if dept['name'] == dept_name:
            add_or_update_monthly(dept['monthly'], month, updates)
            return

# ========== Company Total ==========
# 注：福鹿事业部+十角兽已合并为福鹿事业部（11月起，原名"终端"）
total_ft = len(fulltime)
total_intern = len(df[df['用工类型'] == '实习'])
total_jc = len(join_mon)
total_lc = len(leave_mon)
total_wjc = len(weekly_join)
total_wlc = len(weekly_leave)

add_or_update_monthly(data['companyTotal'], '12月', {
    'startCount': total_ft + total_intern,
    'fullTime': total_ft,
    'intern': total_intern,
    'joinCount': total_jc,
    'leaveCount': total_lc,
    'netChange': total_jc - total_lc,
    'weeklyJoinCount': total_wjc,
    'weeklyLeaveCount': total_wlc,
})

# ========== Organizations ==========
# 11月起：福鹿事业部+十角兽合并为"福鹿事业部"（原名"终端"）
# 从底表自动获取归并后的一级组织列表（不再硬编码）
# 归并规则：数科中心→职能中台（历史），十角兽→福鹿事业部（11月起）
all_orgs = df['一级组织'].unique().tolist()
# 归并后的组织名：替换后得到
mapped_orgs = df['一级组织'].replace({'数科中心': '职能中台', '十角兽': '福鹿事业部'}).unique().tolist()
# 过滤掉已合并的旧组织（十角兽已合并到福鹿事业部，它单独在 sjsData 里显示历史）
org_list = [o for o in mapped_orgs if o != '十角兽']

org_stats = {}
for org_name in org_list:
    ft = len(fulltime[fulltime['一级组织'] == org_name])
    intern = len(df[(df['一级组织'] == org_name) & (df['用工类型'] == '实习')])
    jc = len(join_mon[join_mon['一级组织'] == org_name])
    lc = len(leave_mon[leave_mon['一级组织'] == org_name])
    wjc = len(weekly_join[weekly_join['一级组织'] == org_name])
    wlc = len(weekly_leave[weekly_leave['一级组织'] == org_name])
    org_stats[org_name] = {
        'startCount': ft + intern,
        'fullTime': ft,
        'intern': intern,
        'joinCount': jc,
        'leaveCount': lc,
        'netChange': jc - lc,
        'weeklyJoinCount': wjc,
        'weeklyLeaveCount': wlc,
    }
print(f"从底表动态识别到一级组织: {list(org_stats.keys())}")

# 清理 organizations：底表没有的组织名，且末月无有效数据（fullTime==0），删除
# 比如之前误创建的"其他"现在底表没有了
valid_org_names = set(org_stats.keys())
# 数科中心是历史保留的，不在底表里但要保留；福鹿事业部现在底表里就有，不再算纯历史
historical_orgs = {'数科中心'}
data['organizations'] = [
    o for o in data['organizations']
    if o['name'] in valid_org_names or o['name'] in historical_orgs
]
# 去重：如果有同名组织（如历史福鹿事业部+新合并的福鹿事业部），合并 monthly
_seen = {}
_deduped = []
for o in data['organizations']:
    if o['name'] not in _seen:
        _seen[o['name']] = o
        _deduped.append(o)
    else:
        # 合并 monthly：取并集，同月数据以后写入的为准
        existing = _seen[o['name']]
        existing_months = {m['month']: m for m in existing['monthly']}
        for m in o['monthly']:
            existing_months[m['month']] = m
        existing['monthly'] = sorted(existing_months.values(), key=lambda x: int(x['month'].replace('月', '')))
data['organizations'] = _deduped
print(f"清理后 organizations: {[o['name'] for o in data['organizations']]}")

# 确保 organizations 里有所有识别到的组织条目（先创建，后面才能更新 monthly）
for new_org in org_stats:
    if not any(o['name'] == new_org for o in data['organizations']):
        data['organizations'].append({'name': new_org, 'monthly': []})

for org_name, stats in org_stats.items():
    update_org_monthly(org_name, '12月', stats)

# 福鹿事业部 11月已合并（原名"终端"，现改回"福鹿事业部"）→ 删除11月条目，让末月停在10月（历史数据保留）
# 同时把6月之前的 startCount/fullTime 置为 None（图表不画0值段）
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# sjsData(十角兽) 11月已并入福鹿事业部 → 删除11月条目（历史数据保留）
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# SKIP: 12月不需要删福鹿/十角兽条目
# ========== zxwSubTotal ==========
zxw_ft = len(fulltime[fulltime['一级组织'] == '中小微事业群'])
zxw_jc = len(join_mon[join_mon['一级组织'] == '中小微事业群'])
zxw_lc = len(leave_mon[leave_mon['一级组织'] == '中小微事业群'])
zxw_wjc = len(weekly_join[weekly_join['一级组织'] == '中小微事业群'])
zxw_wlc = len(weekly_leave[weekly_leave['一级组织'] == '中小微事业群'])

# 更新 analysisNotes - 8月不追加备注

add_or_update_monthly(data['zxwSubTotal'], '12月', {
    'startCount': zxw_ft,
    'fullTime': zxw_ft,
    'intern': 0,
    'joinCount': zxw_jc,
    'leaveCount': zxw_lc,
    'netChange': zxw_jc - zxw_lc,
    'weeklyJoinCount': zxw_wjc,
    'weeklyLeaveCount': zxw_wlc,
})

# ========== zxwSubDepartments 在职人数 ==========
zxw = fulltime[fulltime['一级组织'] == '中小微事业群']
zxw_regional = zxw[zxw['二级组织'] == '区域团队']

dept_counts = {
    '京津片区': len(zxw_regional[zxw_regional['三级组织'] == '京津片区']),
    '鲁鄂豫片区': len(zxw_regional[zxw_regional['三级组织'] == '鲁鄂豫片区']),
    '粤闽赣片区': len(zxw_regional[zxw_regional['三级组织'] == '粤闽赣片区']),
    '沪浙片区': len(zxw_regional[zxw_regional['三级组织'] == '沪浙片区']),
    '苏皖片区': len(zxw_regional[zxw_regional['三级组织'] == '苏皖片区']),
    '辽蒙片区': len(zxw_regional[zxw_regional['三级组织'] == '辽蒙片区']),
    '直辖分公司': len(zxw[zxw['三级组织'] == '直辖分公司']),
    '全国服务中心': len(zxw[zxw['二级组织'] == '全国服务中心']),
    '大客户部': len(zxw[zxw['二级组织'] == '大客户部']),
    '市场中心': len(zxw[zxw['二级组织'] == '市场中心']),
    '运营中心': len(zxw[zxw['二级组织'] == '运营中心']),
    '总部客成中心': len(zxw[zxw['二级组织'] == '总部客成中心']),
    '小微团队': len(zxw[zxw['二级组织'] == '小微团队']),
}

# 直属区域团队 = 区域团队总计 - 各片区/直辖分公司
regional_total = len(zxw_regional)
piandxia_total = sum(dept_counts[k] for k in ['京津片区', '鲁鄂豫片区', '粤闽赣片区', '沪浙片区', '苏皖片区', '辽蒙片区', '直辖分公司'])
dept_counts['直属区域团队'] = regional_total - piandxia_total

# 直属中小微事业群保持之前的数据
for dept in data['zxwSubDepartments']:
    if dept['name'] == '直属中小微事业群':
        for item in dept['monthly']:
            if item['month'] == '8月':
                dept_counts['直属中小微事业群'] = item['startCount']
                break
        break

# ========== zxwSubDepartments 入职离职统计 ==========
zxw_join_mon = join_mon[join_mon['一级组织'] == '中小微事业群']
zxw_leave_mon = leave_mon[leave_mon['一级组织'] == '中小微事业群']
zxw_wjoin = weekly_join[weekly_join['一级组织'] == '中小微事业群']
zxw_wleave = weekly_leave[weekly_leave['一级组织'] == '中小微事业群']

def count_by_org3(df, col='三级组织'):
    result = {}
    for _, row in df.iterrows():
        org3 = row[col]
        if pd.isna(org3):
            org3 = '未知'
        result[org3] = result.get(org3, 0) + 1
    return result

join_by_org3 = count_by_org3(zxw_join_mon)
leave_by_org3 = count_by_org3(zxw_leave_mon)
wjoin_by_org3 = count_by_org3(zxw_wjoin)
wleave_by_org3 = count_by_org3(zxw_wleave)

def count_by_org2(df, col='二级组织'):
    result = {}
    for _, row in df.iterrows():
        org2 = row[col]
        if pd.isna(org2):
            org2 = '未知'
        result[org2] = result.get(org2, 0) + 1
    return result

join_by_org2 = count_by_org2(zxw_join_mon)
leave_by_org2 = count_by_org2(zxw_leave_mon)
wjoin_by_org2 = count_by_org2(zxw_wjoin)
wleave_by_org2 = count_by_org2(zxw_wleave)

org3_to_dept = {
    '京津片区': '京津片区',
    '鲁鄂豫片区': '鲁鄂豫片区',
    '粤闽赣片区': '粤闽赣片区',
    '沪浙片区': '沪浙片区',
    '苏皖片区': '苏皖片区',
    '辽蒙片区': '辽蒙片区',
    '直辖分公司': '直辖分公司',
}

for dept_name, count in dept_counts.items():
    if dept_name == '直属中小微事业群':
        continue

    jc = 0
    lc = 0
    wjc = 0
    wlc = 0

    if dept_name in org3_to_dept:
        org3 = [k for k, v in org3_to_dept.items() if v == dept_name][0]
        jc = join_by_org3.get(org3, 0)
        lc = leave_by_org3.get(org3, 0)
        wjc = wjoin_by_org3.get(org3, 0)
        wlc = wleave_by_org3.get(org3, 0)
    elif dept_name in ['全国服务中心', '大客户部', '市场中心', '运营中心', '总部客成中心', '小微团队', '直属区域团队']:
        jc = join_by_org2.get(dept_name, 0)
        lc = leave_by_org2.get(dept_name, 0)
        wjc = wjoin_by_org2.get(dept_name, 0)
        wlc = wleave_by_org2.get(dept_name, 0)

    update_zxw_dept(dept_name, '12月', {
        'startCount': count,
        'fullTime': count,
        'intern': 0,
        'joinCount': jc,
        'leaveCount': lc,
        'netChange': jc - lc,
        'weeklyJoinCount': wjc,
        'weeklyLeaveCount': wlc,
    })

# ========== 更新 zxwSubDepartments children (分公司/办事处) 数据 ==========
def count_by_org4(df, col='四级组织'):
    result = {}
    for _, row in df.iterrows():
        org4 = row[col]
        if pd.isna(org4):
            org4 = '未知'
        result[org4] = result.get(org4, 0) + 1
    return result

join_by_org4 = count_by_org4(zxw_join_mon)
leave_by_org4 = count_by_org4(zxw_leave_mon)
wjoin_by_org4 = count_by_org4(zxw_wjoin)
wleave_by_org4 = count_by_org4(zxw_wleave)

for dept in data['zxwSubDepartments']:
    if 'children' not in dept:
        continue
    for child in dept['children']:
        if '直属' in child['name']:
            continue
        child_name = child['name']
        jc = join_by_org4.get(child_name, 0)
        lc = leave_by_org4.get(child_name, 0)
        wjc = wjoin_by_org4.get(child_name, 0)
        wlc = wleave_by_org4.get(child_name, 0)
        # 统计在职人数
        child_df = zxw[zxw['四级组织'] == child_name]
        child_ft = len(child_df)
        child_intern = 0
        add_or_update_monthly(child['monthly'], '12月', {
            'startCount': child_ft + child_intern,
            'fullTime': child_ft,
            'intern': child_intern,
            'joinCount': jc,
            'leaveCount': lc,
            'netChange': jc - lc,
            'weeklyJoinCount': wjc,
            'weeklyLeaveCount': wlc,
        })

# ========== 更新 sequence-ratio-data.json ==========
cs_positions = ['客户成功专员', '客户成功主管', '高级客户成功专员', '实施专员', '实施主管']
sales_positions = ['销售专员', '销售主管']
mgmt_positions = ['城市负责人', '客户成功经理', '区域总经理', '助理总裁', '办事处经理', '副总裁', '客户成功总监']

zxw_region_all = fulltime[(fulltime['一级组织'] == '中小微事业群') & (fulltime['二级组织'] == '区域团队')]
cs_count = len(zxw_region_all[zxw_region_all['岗位'].isin(cs_positions)])
sales_count = len(zxw_region_all[zxw_region_all['岗位'].isin(sales_positions)])
mgmt_count = len(zxw_region_all[zxw_region_all['岗位'].isin(mgmt_positions)])
ratio = round((cs_count + sales_count) / mgmt_count, 2) if mgmt_count > 0 else 0

with open('src/data/sequence-ratio-data.json', 'r', encoding='utf-8') as f:
    seq_data = json.load(f)

seq_data['updateDate'] = data['updateDate']
# 追加8月数据(避免重复)
existing_seq_months = {item['month']: i for i, item in enumerate(seq_data['data'])}
new_seq = {
    'month': '12月',
    'customerSuccess': cs_count,
    'sales': sales_count,
    'management': mgmt_count,
    'guanMinRatio': ratio,
}
if '12月' in existing_seq_months:
    seq_data['data'][existing_seq_months['12月']] = new_seq
else:
    seq_data['data'].append(new_seq)

with open('src/data/sequence-ratio-data.json', 'w', encoding='utf-8') as f:
    json.dump(seq_data, f, ensure_ascii=False, indent=2)

# ========== 更新 sales-cs-data.json ==========
with open('src/data/sales-cs-data.json', 'r', encoding='utf-8') as f:
    sc_data = json.load(f)

sc_data['updateDate'] = data['updateDate']

zxw_ft_all = fulltime[fulltime['一级组织'] == '中小微事业群']
regional = zxw_ft_all[zxw_ft_all['二级组织'] == '区域团队']
zhixia = zxw_ft_all[zxw_ft_all['三级组织'] == '直辖分公司']

pos_map = {
    '销售专员': 'salesSpecialist',
    '销售主管': 'salesManager',
    '客户成功经理': 'csManager',
    '客户成功主管': 'csSupervisor',
    '客户成功专员': 'csSpecialist',
    '高级客户成功专员': 'csSpecialist',
    '实施主管': 'implementSupervisor',
    '实施专员': 'implementSpecialist',
}

def count_positions(df):
    counts = {v: 0 for v in pos_map.values()}
    for _, row in df.iterrows():
        pos = row['岗位']
        if pos in pos_map:
            counts[pos_map[pos]] += 1
    return counts

national = count_positions(zxw_ft_all[zxw_ft_all['二级组织'].isin(['区域团队']) | (zxw_ft_all['三级组织'] == '直辖分公司')])
national['region'] = '全国'
national['branch'] = '全国'
sc_data['summary'] = national

for region in sc_data['regions']:
    rname = region['regionName']
    if rname == '直辖分公司':
        region_df = zhixia
    else:
        region_df = regional[regional['三级组织'] == rname]
    
    reg_summary = count_positions(region_df)
    reg_summary['region'] = rname
    reg_summary['branch'] = rname
    region['summary'] = reg_summary
    
    for branch in region['branches']:
        bname = branch['branch']
        branch_df = region_df[region_df['四级组织'] == bname]
        counts = count_positions(branch_df)
        branch.update(counts)

with open('src/data/sales-cs-data.json', 'w', encoding='utf-8') as f:
    json.dump(sc_data, f, ensure_ascii=False, indent=2)

# 保存
# 保存前统一排序所有 monthly（按月份数字），防止字符串序导致末月判断错误
_month_key = lambda m: int(m['month'].replace('月', ''))
for item in data['companyTotal']: pass  # 已是序
for org in data['organizations']:
    org['monthly'] = sorted(org['monthly'], key=_month_key)
for sub in data.get('zxwSubDepartments', []):
    sub['monthly'] = sorted(sub['monthly'], key=_month_key)
if 'zxwSubTotal' in data:
    data['zxwSubTotal'] = sorted(data['zxwSubTotal'], key=_month_key)

with open('src/data/personnel-data.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print('更新完成！')
print(f'公司总人数: {total_ft + total_intern} (全职{total_ft} + 实习{total_intern})')
print(f'本周入职: {total_wjc}, 本周离职: {total_wlc}')
print(f'12月累计入职: {total_jc}, 12月累计离职: {total_lc}')