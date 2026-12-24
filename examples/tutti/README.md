# Two seconds of tutti · 把两秒齐奏拆开听

[▶ Hear the mix at 01:57.500](https://cuimao777.github.io/the-72nd-chair/?lang=en&t=117.5#hall) · [▶ 从 01:57.500 开始听](https://cuimao777.github.io/the-72nd-chair/?lang=zh&t=117.5#hall) · [Methods](../../guide/METHODS.md) · [实验方法](../../guide/METHODS.zh-CN.md)

**72 players · 392 new cues · 96,000 stereo sample frames.** These nine WAV files span the same two seconds of the studio mix. The first six buses carry the musicians. The last two add room reverberation and stage sound.

**72 位乐手在这两秒里一共起音 392 次。** 九个 WAV 文件都截取自同一时段，各有 96,000 个立体声采样帧。前六个分组承载乐手的演奏，最后两个分组加入厅堂混响和舞台音效。

| WAV | Signal · 内容 | Chairs · 席号 | Cues · 起音 | Sample peak · 采样峰值 |
|---|---|---:|---:|---:|
| [00](00-concert.wav) | Concert master · 现场母带 | 01–72 | **392** | −1.56 dBFS |
| [01](01-strings.wav) | Strings · 弦乐 | 01–42 | 231 | −4.52 dBFS |
| [02](02-winds.wav) | Woodwinds · 木管 | 43–52 | 57 | −8.68 dBFS |
| [03](03-brass.wav) | Brass · 铜管 | 53–65 | 52 | −7.18 dBFS |
| [04](04-harp_keys.wav) | Harp and celesta · 竖琴与钢片琴 | 66–67 | 20 | −7.79 dBFS |
| [05](05-percussion.wav) | Percussion · 打击乐 | 68–71 | 26 | −5.87 dBFS |
| [06](06-crystal.wav) | Crystal glasses · 水晶杯 | 72 | 6 | −26.67 dBFS |
| [07](07-hall.wav) | Hall return · 厅堂混响 | — | — | −8.97 dBFS |
| [08](08-foley.wav) | Stage effects · 舞台音效 | — | — | −102.63 dBFS |

## Try it by ear · 用耳朵比较

1. **Solo 01 and 03 together.** Add 07 and listen for the change in distance. **先听 01 和 03。** 加入 07，听听弦乐和铜管离你有多远。
2. **Compare two chairs.** [Violin 22](https://cuimao777.github.io/the-72nd-chair/?seat=22&t=117.5#hall) has fifteen cues. [Tuba 65](https://cuimao777.github.io/the-72nd-chair/?seat=65&t=117.5#hall) waits 1.144 seconds before its only attack in this window. **对比两个席位。** 第 22 席第二小提琴起音 15 次，第 65 席大号等了 1.144 秒才吹出这两秒里唯一的一声。
3. **Listen for the quietest bus.** Track 08 is almost silent here. Removing it still changes the sum by up to 62 integer steps. **关注最安静的分组。** 08 在此处几乎听不到，但去掉它，混音和母带的最大差值就会达到 62 个整数单位。

## Check it in samples · 逐采样核验

Run this from the repository root with Python 3.10+. 在仓库根目录用 Python 3.10 或更新版本运行。

```bash
python tools/reproduce.py --check
```

For every left and right sample, add 01–08 at unity gain and subtract 00. The maximum absolute difference is **zero**. Work in integers, with no sample-rate conversion, gain normalization or dither. The web solos have separate listening gains and AAC encoding.

将 01–08 以原始电平相加，再减去 00，左右声道分别逐采样计算，最大绝对差值为 **0**。核验时使用整数，不改变采样率，不做响度归一化，也不添加抖动噪声。网页独听版经过监听增益调整与 AAC 编码。

**Format · 格式**　48 kHz · 24-bit PCM · stereo · `[5,640,000, 5,736,000)` · 117.500–119.500 s

[PCM checksums · 片段校验值](manifest.csv) · [Results · 计算结果](../../data/results.json) · [Full concert · 音乐会首页](../../README.md) · [中文首页](../../README.zh-CN.md)
