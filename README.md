# 王舒畅 · 作品集

四个项目的源码，都在这个仓库里。

打开 `index.html` 是首页，每个作品的详情在 `work/` 下。两个能在线上直接点开：`demo/shixu/` 是节气平台的演示版，`works/` 是四份前端练习。

## 本地预览

双击 `index.html` 就能看，图片和样式都是相对路径。

想验证页面之间跳转，可以跑：

```
python serve.py
```

然后打开 http://127.0.0.1:8080 。

Windows 上换成 `python -m http.server` 会发现样式全丢了，原因是系统把 `.css` 注册成了 `application/x-css`，浏览器不认，`serve.py` 里重新登记了类型。线上托管没这个问题。

## 三个带后端的项目

节气平台，FastAPI + SQLite：

```
cd source/shixu/backend
pip install -r requirements.txt
python run.py
```

跑起来在 http://127.0.0.1:8000 。

座位预约系统，Flask + SQLite：

```
cd source/seat/miniprogram
pip install -r ../requirements.txt
python app.py
```

演示账号是学生 `20230002`、管理员 `20230001`。业务规则的 23 条测试用 `python tests/run_tests.py` 跑。

运动目标检测，NumPy + SciPy + Pillow：

```
cd source/detect
python detect.py
python eval_stats.py
python compare.py
```

第一次跑之前要把 `detect.py` 顶上的 `IMG_DIR` 指到帧图目录，行车记录仪那批图没放进仓库。`detect.py` 出标注图和检测结果，`eval_stats.py` 出统计和曲线，`compare.py` 拿帧差法和背景差分做对照。

## demo/shixu 的来历

真实版本要起 Python 后端，而 GitHub Pages 只能放静态文件。做法是先把接口返回的数据导出来，再用 `mock-api.js` 接管 `/api` 请求，前端业务代码一行没改，所以界面和跑后端时一样。后端逻辑仍然在 `source/shixu/backend`。

## 关于数据

截图都是本地实际运行截的，没修图。节气的气候数值取华东地区多年平均，只用于演示。检测用的视频帧涉及他人肖像，没放进来。
