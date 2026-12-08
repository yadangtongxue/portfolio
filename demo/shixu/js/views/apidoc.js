/* 接口文档：读取后端 /openapi.json 自动渲染，保证文档与实现同源 */
import { esc, setAccent } from '../ui.js';

export async function renderApiDoc(el) {
  setAccent('#4E6E6B');
  const spec = await fetch('/openapi.json').then((r) => r.json());
  const groups = {};
  Object.entries(spec.paths).forEach(([path, methods]) => {
    Object.entries(methods).forEach(([method, op]) => {
      const tag = (op.tags && op.tags[0]) || '其他';
      (groups[tag] = groups[tag] || []).push({
        method: method.toUpperCase(), path, summary: op.summary || '',
      });
    });
  });
  const total = Object.values(groups).reduce((a, g) => a + g.length, 0);

  el.innerHTML = `
  <div class="wrap">
    <section class="section">
      <div class="section__head">
        <div>
          <span class="chapter">接口</span>
          <h2 class="section__title">后端接口总览</h2>
          <p class="section__sub">由 FastAPI 自动生成的 OpenAPI 描述实时渲染，共 ${total} 个接口、${Object.keys(groups).length} 个能力域</p>
        </div>
        <div class="rule"></div>
        <a class="btn btn--ghost btn--sm" href="/docs" target="_blank" rel="noopener">打开交互式文档</a>
      </div>

      <div class="entries" style="margin-bottom:34px">
        <div class="entry" style="cursor:default">
          <span class="entry__no">分层</span>
          <h3>四层架构</h3>
          <p>路由层只做校验与封装，业务规则集中在服务层，SQL 收敛在仓储层，跨层依赖单向。</p>
          <ul class="entry__list">
            <li><span>api /</span><span>请求编排</span></li>
            <li><span>services /</span><span>领域规则</span></li>
            <li><span>repositories /</span><span>数据访问</span></li>
          </ul>
        </div>
        <div class="entry" style="cursor:default">
          <span class="entry__no">契约</span>
          <h3>显式数据契约</h3>
          <p>请求体全部用 Pydantic 模型声明，字段约束写进类型，非法输入由框架直接拦截。</p>
          <ul class="entry__list">
            <li><span>QARequest</span><span>question ≤ 200 字</span></li>
            <li><span>QuizSubmit</span><span>答案数组</span></li>
            <li><span>NoteCreate</span><span>笔记 ≤ 500 字</span></li>
          </ul>
        </div>
        <div class="entry" style="cursor:default">
          <span class="entry__no">部署</span>
          <h3>同源单进程</h3>
          <p>静态资源与 API 挂在同一端口，一条命令启动，避免跨域与环境变量配置。</p>
          <ul class="entry__list">
            <li><span>静态目录</span><span>/ → frontend</span></li>
            <li><span>接口前缀</span><span>/api</span></li>
            <li><span>数据库</span><span>SQLite 单文件</span></li>
          </ul>
        </div>
      </div>

      ${Object.entries(groups).map(([tag, rows]) => `
        <div class="api-group">
          <h4>${esc(tag)} <em>${rows.length}</em></h4>
          ${rows.map((r) => `
            <div class="api-row">
              <span class="api-method api-method--${r.method.toLowerCase()}">${r.method}</span>
              <code>${esc(r.path)}</code>
              <span class="api-sum">${esc(r.summary)}</span>
            </div>`).join('')}
        </div>`).join('')}
    </section>
  </div>`;
}
