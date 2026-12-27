export type ProvinceOption = {
  region: string;
  label: string;
  cities: string[];
};

export type ProvinceGroup = {
  group: string;
  provinces: ProvinceOption[];
};

export const provinceGroups: ProvinceGroup[] = [
  {
    group: "常用",
    provinces: [
      { region: "北京", label: "北京市", cities: ["北京"] },
      { region: "上海", label: "上海市", cities: ["上海"] },
      { region: "广东", label: "广东省", cities: ["广州", "深圳", "珠海", "汕头", "佛山", "韶关", "湛江", "肇庆", "江门", "茂名", "惠州", "梅州", "汕尾", "河源", "阳江", "清远", "东莞", "中山", "潮州", "揭阳", "云浮"] },
      { region: "浙江", label: "浙江省", cities: ["杭州", "宁波", "温州", "嘉兴", "湖州", "绍兴", "金华", "衢州", "舟山", "台州", "丽水"] },
      { region: "江苏", label: "江苏省", cities: ["南京", "无锡", "徐州", "常州", "苏州", "南通", "连云港", "淮安", "盐城", "扬州", "镇江", "泰州", "宿迁"] },
      { region: "四川", label: "四川省", cities: ["成都", "自贡", "攀枝花", "泸州", "德阳", "绵阳", "广元", "遂宁", "内江", "乐山", "南充", "眉山", "宜宾", "广安", "达州", "雅安", "巴中", "资阳", "阿坝", "甘孜", "凉山"] }
    ]
  },
  {
    group: "华北",
    provinces: [
      { region: "天津", label: "天津市", cities: ["天津"] },
      { region: "河北", label: "河北省", cities: ["石家庄", "唐山", "秦皇岛", "邯郸", "邢台", "保定", "张家口", "承德", "沧州", "廊坊", "衡水"] },
      { region: "山西", label: "山西省", cities: ["太原", "大同", "阳泉", "长治", "晋城", "朔州", "晋中", "运城", "忻州", "临汾", "吕梁"] },
      { region: "内蒙古", label: "内蒙古自治区", cities: ["呼和浩特", "包头", "乌海", "赤峰", "通辽", "鄂尔多斯", "呼伦贝尔", "巴彦淖尔", "乌兰察布", "兴安盟", "锡林郭勒盟", "阿拉善盟"] }
    ]
  },
  {
    group: "东北",
    provinces: [
      { region: "辽宁", label: "辽宁省", cities: ["沈阳", "大连", "鞍山", "抚顺", "本溪", "丹东", "锦州", "营口", "阜新", "辽阳", "盘锦", "铁岭", "朝阳", "葫芦岛"] },
      { region: "吉林", label: "吉林省", cities: ["长春", "吉林", "四平", "辽源", "通化", "白山", "松原", "白城", "延边"] },
      { region: "黑龙江", label: "黑龙江省", cities: ["哈尔滨", "齐齐哈尔", "鸡西", "鹤岗", "双鸭山", "大庆", "伊春", "佳木斯", "七台河", "牡丹江", "黑河", "绥化", "大兴安岭"] }
    ]
  },
  {
    group: "华东",
    provinces: [
      { region: "安徽", label: "安徽省", cities: ["合肥", "芜湖", "蚌埠", "淮南", "马鞍山", "淮北", "铜陵", "安庆", "黄山", "滁州", "阜阳", "宿州", "六安", "亳州", "池州", "宣城"] },
      { region: "福建", label: "福建省", cities: ["福州", "厦门", "莆田", "三明", "泉州", "漳州", "南平", "龙岩", "宁德"] },
      { region: "江西", label: "江西省", cities: ["南昌", "景德镇", "萍乡", "九江", "新余", "鹰潭", "赣州", "吉安", "宜春", "抚州", "上饶"] },
      { region: "山东", label: "山东省", cities: ["济南", "青岛", "淄博", "枣庄", "东营", "烟台", "潍坊", "济宁", "泰安", "威海", "日照", "临沂", "德州", "聊城", "滨州", "菏泽"] }
    ]
  },
  {
    group: "中南",
    provinces: [
      { region: "河南", label: "河南省", cities: ["郑州", "开封", "洛阳", "平顶山", "安阳", "鹤壁", "新乡", "焦作", "濮阳", "许昌", "漯河", "三门峡", "南阳", "商丘", "信阳", "周口", "驻马店", "济源"] },
      { region: "湖北", label: "湖北省", cities: ["武汉", "黄石", "十堰", "宜昌", "襄阳", "鄂州", "荆门", "孝感", "荆州", "黄冈", "咸宁", "随州", "恩施", "仙桃", "潜江", "天门", "神农架"] },
      { region: "湖南", label: "湖南省", cities: ["长沙", "株洲", "湘潭", "衡阳", "邵阳", "岳阳", "常德", "张家界", "益阳", "郴州", "永州", "怀化", "娄底", "湘西"] },
      { region: "广西", label: "广西壮族自治区", cities: ["南宁", "柳州", "桂林", "梧州", "北海", "防城港", "钦州", "贵港", "玉林", "百色", "贺州", "河池", "来宾", "崇左"] },
      { region: "海南", label: "海南省", cities: ["海口", "三亚", "三沙", "儋州", "五指山", "琼海", "文昌", "万宁", "东方", "定安", "屯昌", "澄迈", "临高", "白沙", "昌江", "乐东", "陵水", "保亭", "琼中"] }
    ]
  },
  {
    group: "西南",
    provinces: [
      { region: "重庆", label: "重庆市", cities: ["重庆"] },
      { region: "贵州", label: "贵州省", cities: ["贵阳", "六盘水", "遵义", "安顺", "毕节", "铜仁", "黔西南", "黔东南", "黔南"] },
      { region: "云南", label: "云南省", cities: ["昆明", "曲靖", "玉溪", "保山", "昭通", "丽江", "普洱", "临沧", "楚雄", "红河", "文山", "西双版纳", "大理", "德宏", "怒江", "迪庆"] },
      { region: "西藏", label: "西藏自治区", cities: ["拉萨", "日喀则", "昌都", "林芝", "山南", "那曲", "阿里"] }
    ]
  },
  {
    group: "西北",
    provinces: [
      { region: "陕西", label: "陕西省", cities: ["西安", "铜川", "宝鸡", "咸阳", "渭南", "延安", "汉中", "榆林", "安康", "商洛"] },
      { region: "甘肃", label: "甘肃省", cities: ["兰州", "嘉峪关", "金昌", "白银", "天水", "武威", "张掖", "平凉", "酒泉", "庆阳", "定西", "陇南", "临夏", "甘南"] },
      { region: "青海", label: "青海省", cities: ["西宁", "海东", "海北", "黄南", "海南", "果洛", "玉树", "海西"] },
      { region: "宁夏", label: "宁夏回族自治区", cities: ["银川", "石嘴山", "吴忠", "固原", "中卫"] },
      { region: "新疆", label: "新疆维吾尔自治区", cities: ["乌鲁木齐", "克拉玛依", "吐鲁番", "哈密", "昌吉", "博尔塔拉", "巴音郭楞", "阿克苏", "克孜勒苏", "喀什", "和田", "伊犁", "塔城", "阿勒泰", "石河子", "阿拉尔", "图木舒克", "五家渠", "北屯", "铁门关", "双河", "可克达拉", "昆玉", "胡杨河", "新星", "白杨"] }
    ]
  },
  {
    group: "港澳台",
    provinces: [
      { region: "香港", label: "香港特别行政区", cities: ["香港"] },
      { region: "澳门", label: "澳门特别行政区", cities: ["澳门"] },
      { region: "台湾", label: "台湾省", cities: ["台北", "新北", "桃园", "台中", "台南", "高雄", "基隆", "新竹", "嘉义"] }
    ]
  }
];

export const provinceOptions = provinceGroups.flatMap((group) => group.provinces);

export function cityOptionsForProvince(region: string): string[] {
  return provinceOptions.find((item) => item.region === region)?.cities ?? [];
}

const regionalZones: Record<string, string> = {
  香港: "Asia/Hong_Kong", 澳门: "Asia/Macau", 台湾: "Asia/Taipei"
};

export function regionTimezone(region: string): string {
  return regionalZones[region] ?? "Asia/Shanghai";
}

export const commonZones: Record<string, string> = {
  "Asia/Shanghai": "北京时间", "Asia/Hong_Kong": "香港", "Asia/Macau": "澳门",
  "Asia/Taipei": "台北", "Asia/Urumqi": "新疆时间", "Asia/Tokyo": "东京",
  "Asia/Seoul": "首尔", "Asia/Singapore": "新加坡", "Asia/Bangkok": "曼谷",
  "Asia/Kolkata": "加尔各答", "Asia/Kathmandu": "加德满都", "Asia/Thimphu": "廷布",
  "Europe/London": "伦敦", "Europe/Paris": "巴黎", "Europe/Berlin": "柏林",
  "Australia/Sydney": "悉尼", "Pacific/Auckland": "奥克兰",
  "America/New_York": "纽约", "America/Chicago": "芝加哥", "America/Denver": "丹佛",
  "America/Los_Angeles": "洛杉矶", "America/Vancouver": "温哥华", "America/Toronto": "多伦多",
  UTC: "世界协调时"
};

export const otherZones = (Intl.supportedValuesOf?.("timeZone") ?? []).filter(zone => !(zone in commonZones));
