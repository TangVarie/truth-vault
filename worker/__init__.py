"""worker — Railway 批量 LLM worker(特征层抽取 + 按点派夜跑)。

为什么独立成包:当初 essence / 策展在 GitHub Actions 里跑, 海外 runner 连不上旧中转站, 就搬到 Railway 由 GitHub
调本服务触发, 保留 GitHub 的"失败→邮件"告警(D-038 收尾 / docs/17 §7-D)。D-100 换站后 essence / 策展回到 GitHub 直跑,
这里只剩特征层 /annotate-features 和派夜跑的定时器(nightly_timer.py)。
"""
