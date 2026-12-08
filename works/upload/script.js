// 文件上传与预览：把选中的图片显示到指定 Image 控件
// 核心要求：每次上传都将图片显示到指定的 Image 控件中，覆盖原有图片。

(function () {
  'use strict';

  const dropZone = document.getElementById('dropZone');
  const fileInput = document.getElementById('fileInput');
  const pickBtn = document.getElementById('pickBtn');
  const clearBtn = document.getElementById('clearBtn');
  const preview = document.getElementById('preview');
  const placeholder = document.getElementById('previewPlaceholder');
  const fileInfo = document.getElementById('fileInfo');
  const history = document.getElementById('history');

  // 记录本次会话上传过的图片（仅用于历史缩略图展示）
  const uploaded = [];

  // 用 FileReader 把图片文件读成 DataURL
  function readAsDataURL(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(file);
    });
  }

  // 把图片显示到“指定的 Image 控件”，覆盖上一张
  async function showInImageControl(file) {
    const dataUrl = await readAsDataURL(file);

    // 关键步骤：设置 src，新图覆盖控件中原有的图片
    preview.src = dataUrl;
    preview.classList.add('loaded');
    placeholder.style.display = 'none';

    // 文件信息
    const sizeKB = (file.size / 1024).toFixed(1);
    const time = new Date().toLocaleTimeString('zh-CN');
    fileInfo.textContent = `当前显示：${file.name}（${sizeKB} KB，上传于 ${time}）— 已覆盖原图`;

    clearBtn.disabled = false;
  }

  // 处理一批选中的文件：只把“最后一张”放进指定 Image 控件（覆盖），其余进历史
  async function handleFiles(fileList) {
    const files = Array.from(fileList).filter(f => f.type.startsWith('image/'));
    if (files.length === 0) {
      fileInfo.textContent = '未选择图片文件';
      return;
    }

    // 依次读取，最终留在指定 Image 控件的是最后一张（即最新上传）
    for (const file of files) {
      await showInImageControl(file);   // 每次都覆盖上一张
      addToHistory(file);
    }
  }

  // 历史缩略图（不覆盖主控件，仅作记录）
  function addToHistory(file) {
    const url = URL.createObjectURL(file);
    if (uploaded.length === 0) {
      history.innerHTML = ''; // 清除“暂无”占位
    }
    const box = document.createElement('div');
    box.className = 'thumb';
    const img = document.createElement('img');
    img.src = url;
    img.alt = file.name;
    box.appendChild(img);
    history.appendChild(box);
    uploaded.push(file);
  }

  // 清空
  function clearAll() {
    preview.removeAttribute('src');
    preview.classList.remove('loaded');
    placeholder.style.display = '';
    fileInfo.textContent = '未选择任何图片';
    history.innerHTML = '<span class="empty">暂无上传记录</span>';
    uploaded.length = 0;
    clearBtn.disabled = true;
    fileInput.value = '';
  }

  // 事件绑定：点击拖拽区 / 按钮 触发文件选择
  dropZone.addEventListener('click', () => fileInput.click());
  pickBtn.addEventListener('click', () => fileInput.click());

  // 键盘可达性
  dropZone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      fileInput.click();
    }
  });

  // 选择文件
  fileInput.addEventListener('change', (e) => {
    handleFiles(e.target.files);
    fileInput.value = ''; // 允许重复选择同一文件
  });

  // 拖拽上传
  ['dragenter', 'dragover'].forEach(evt =>
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropZone.classList.add('dragover');
    })
  );
  ['dragleave', 'drop'].forEach(evt =>
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropZone.classList.remove('dragover');
    })
  );
  dropZone.addEventListener('drop', (e) => {
    if (e.dataTransfer && e.dataTransfer.files) {
      handleFiles(e.dataTransfer.files);
    }
  });

  clearBtn.addEventListener('click', clearAll);
})();
