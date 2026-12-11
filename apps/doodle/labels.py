"""Things visitors are likely to doodle, for CLIP zero-shot recognition: English prompt text -> Chinese label."""

LABELS = {
    # animals
    "cat": "猫", "dog": "小狗", "rabbit": "兔子", "bird": "小鸟", "fish": "鱼", "butterfly": "蝴蝶",
    "bear": "熊", "panda": "熊猫", "lion": "狮子", "tiger": "老虎", "elephant": "大象", "giraffe": "长颈鹿",
    "horse": "马", "cow": "奶牛", "pig": "小猪", "sheep": "绵羊", "monkey": "猴子", "mouse": "老鼠",
    "duck": "鸭子", "chicken": "小鸡", "owl": "猫头鹰", "penguin": "企鹅", "frog": "青蛙", "snake": "蛇",
    "turtle": "乌龟", "whale": "鲸鱼", "dolphin": "海豚", "shark": "鲨鱼", "octopus": "章鱼", "crab": "螃蟹",
    "snail": "蜗牛", "bee": "蜜蜂", "spider": "蜘蛛", "dinosaur": "恐龙", "dragon": "龙", "unicorn": "独角兽",
    "fox": "狐狸", "hedgehog": "刺猬", "squirrel": "松鼠", "deer": "小鹿",
    # nature
    "tree": "树", "flower": "花", "sun": "太阳", "moon": "月亮", "star": "星星", "cloud": "云朵",
    "rainbow": "彩虹", "mountain": "山", "ocean wave": "海浪", "volcano": "火山", "lightning": "闪电",
    "snowman": "雪人", "leaf": "树叶", "mushroom": "蘑菇", "cactus": "仙人掌", "palm tree": "椰子树",
    "island": "小岛", "river": "小河",
    # buildings
    "house": "房子", "castle": "城堡", "tower": "高塔", "bridge": "桥", "lighthouse": "灯塔", "tent": "帐篷",
    "city skyline": "城市", "temple": "寺庙", "windmill": "风车",
    # vehicles
    "car": "汽车", "truck": "卡车", "bus": "公交车", "train": "火车", "airplane": "飞机", "helicopter": "直升机",
    "rocket": "火箭", "sailboat": "帆船", "bicycle": "自行车", "motorcycle": "摩托车", "submarine": "潜水艇",
    "hot air balloon": "热气球", "flying saucer": "飞碟", "tractor": "拖拉机",
    # objects
    "umbrella": "雨伞", "cup": "杯子", "teapot": "茶壶", "chair": "椅子", "lamp": "台灯", "clock": "时钟",
    "book": "书", "mobile phone": "手机", "computer": "电脑", "guitar": "吉他", "drum": "鼓", "camera": "相机",
    "glasses": "眼镜", "hat": "帽子", "crown": "王冠", "shoe": "鞋子", "t-shirt": "T恤", "dress": "裙子",
    "key": "钥匙", "pencil": "铅笔", "balloon": "气球", "kite": "风筝", "gift box": "礼物", "candle": "蜡烛",
    "light bulb": "灯泡", "heart": "爱心", "diamond": "钻石", "sword": "宝剑", "soccer ball": "足球",
    "graphics card": "显卡", "headphones": "耳机", "game controller": "游戏手柄",
    # food
    "apple": "苹果", "banana": "香蕉", "watermelon": "西瓜", "strawberry": "草莓", "grapes": "葡萄",
    "pineapple": "菠萝", "cake": "蛋糕", "ice cream": "冰淇淋", "pizza": "披萨", "hamburger": "汉堡",
    "donut": "甜甜圈", "carrot": "胡萝卜", "lollipop": "棒棒糖",
    # characters
    "smiling face": "笑脸", "person": "小人", "robot": "机器人", "ghost": "小幽灵", "alien": "外星人",
    "astronaut": "宇航员", "mermaid": "美人鱼", "princess": "公主", "superhero": "超级英雄", "monster": "小怪兽",
}
