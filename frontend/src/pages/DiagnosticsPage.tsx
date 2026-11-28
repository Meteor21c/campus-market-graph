import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, CheckCircle2, CircleAlert, Database, GitBranch, Play, RefreshCw, ShieldCheck,
} from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import type { HealthResponse, IntegrityReport } from '../types/api';
import '../graph-showcase.css';

type Scenario = Parameters<typeof apiClient.switchDemoScenario>[0];

const scenarios: { id: Scenario; title: string; description: string; matchSize?: 2 | 3 }[] = [
  { id: 'before_bing', title: '演示开场态', description: '丙的教材暂时下架，查询甲的计算器可查看缺口。', matchSize: 3 },
  { id: 'default', title: '标准演示态', description: '丙的教材在架，甲的计算器可查到三人闭环。', matchSize: 3 },
  { id: 'two_cycle_bonus', title: '双环扩展态', description: '乙的耳机上架，甲的计算器又多出一组双人互换。', matchSize: 2 },
  { id: 'panorama', title: '扩展图谱', description: '追加含互换、三人闭环和单向链的样例。' },
];

export const DiagnosticsPage: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [integrity, setIntegrity] = useState<IntegrityReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<Scenario | null>(null);
  const [loadedScenario, setLoadedScenario] = useState<Scenario | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    const [healthResult, integrityResult] = await Promise.allSettled([
      apiClient.getHealth(),
      apiClient.getIntegrity(),
    ]);
    setHealth(healthResult.status === 'fulfilled' ? healthResult.value : null);
    setIntegrity(integrityResult.status === 'fulfilled' ? integrityResult.value : null);
    const errors = [healthResult, integrityResult].flatMap((result) =>
      result.status === 'rejected'
        ? [result.reason instanceof ApiError ? result.reason.message : '无法读取体检结果']
        : [],
    );
    if (errors.length) setError([...new Set(errors)].join('。'));
    setLoading(false);
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const runScenario = async (scenario: Scenario, title: string) => {
    setBusyAction(scenario);
    setNotice(null);
    setError(null);
    setLoadedScenario(null);
    try {
      await apiClient.switchDemoScenario(scenario);
      setLoadedScenario(scenario);
      setNotice(`已载入${title}`);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '切换演示场景失败');
    } finally {
      setBusyAction(null);
    }
  };

  const connected = health?.neo4j.connected;
  const passedCount = integrity?.rules.filter((rule) => rule.passed).length;
  const activeScenario = scenarios.find((scenario) => scenario.id === loadedScenario);
  const matchLink = `/match?listing=L001&size=${activeScenario?.matchSize ?? 3}`;

  return (
    <div className="graph-showcase diagnostics-showcase">
      <div className="page-header">
        <div>
          <h1 className="page-title">图数据体检与演示控制台</h1>
          <p className="page-subtitle">查看 Neo4j 连接和完整性检查，切换答辩演示场景</p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={loadAll} disabled={loading || busyAction !== null}>
          <RefreshCw size={16} aria-hidden="true" /> {loading ? '正在体检…' : '重新体检'}
        </button>
      </div>

      {notice && <div className="alert alert-success" role="status"><CheckCircle2 size={18} /> {notice}</div>}
      {error && <div className="alert alert-danger" role="alert"><CircleAlert size={18} /> {error}</div>}

      <section className="card diagnostics-health" aria-label="数据库状态" aria-busy={loading}>
        <div className="diagnostics-health-title">
          <span className="diagnostics-icon"><Database size={21} aria-hidden="true" /></span>
          <div>
            <h2>Neo4j</h2>
            <p>{health ? `${health.neo4j.version} · ${health.neo4j.edition}` : '图数据库'}</p>
          </div>
          <span className={`badge ${connected ? 'badge-on' : health ? 'badge-danger' : 'badge-off'}`}>
            {connected ? 'Bolt 已连接' : health ? 'Bolt 未连接' : loading ? '检测中' : '连接状态未知'}
          </span>
        </div>
        <dl className="diagnostics-health-metrics">
          <div><dt>连接耗时</dt><dd>{connected ? health.neo4j.latencyMs : '—'}{connected && <small> ms</small>}</dd></div>
          <div><dt>在架发布</dt><dd>{integrity?.counts.onShelfListings ?? '—'}{integrity && <small> / {integrity.counts.listings} 条</small>}</dd></div>
          <div><dt>可给关系</dt><dd>{integrity?.counts.canGiveEdges ?? '—'}</dd></div>
          <div><dt>完整性通过</dt><dd>{passedCount ?? '—'}{integrity && <small> / {integrity.rules.length} 项</small>}</dd></div>
        </dl>
      </section>

      <section className="card diagnostics-panel">
        <div className="diagnostics-section-heading">
          <h2><Play size={18} aria-hidden="true" /> 演示场景</h2>
          {loadedScenario === 'panorama' ? (
            <Link to="/graph" className="btn btn-secondary btn-sm">
              查看扩展图谱 <ArrowRight size={15} aria-hidden="true" />
            </Link>
          ) : (
            <Link to={matchLink} className="btn btn-secondary btn-sm">
              查看甲的交换方案 <ArrowRight size={15} aria-hidden="true" />
            </Link>
          )}
        </div>
        <div className="diagnostics-scenarios">
          {scenarios.map(({ id, title, description }) => (
            <article key={id} className={`diagnostics-scenario ${loadedScenario === id ? 'active' : ''}`}>
              <div className="diagnostics-scenario-top">
                <h3>{title}</h3>
                {loadedScenario === id && <span className="badge badge-on">已载入</span>}
              </div>
              <p>{description}</p>
              <button type="button" className={`btn btn-sm ${id === 'before_bing' ? 'btn-primary' : 'btn-secondary'}`}
                disabled={busyAction !== null || loading} onClick={() => void runScenario(id, title)}
                aria-label={`载入${title}`}>
                {busyAction === id ? '载入中…' : id === 'panorama' ? '追加样例' : '载入场景'} <ArrowRight size={14} aria-hidden="true" />
              </button>
            </article>
          ))}
        </div>
      </section>

      {integrity && (
        <section className="card diagnostics-panel diagnostics-integrity" aria-busy={loading}>
          <div className="diagnostics-section-heading">
            <h2><ShieldCheck size={19} aria-hidden="true" /> 图数据完整性</h2>
            <div className="diagnostics-integrity-status">
              <span className={`badge ${integrity.ok ? 'badge-on' : 'badge-danger'}`}>
                {integrity.ok ? '全部通过' : '存在异常'}
              </span>
              <time dateTime={integrity.checkedAt} title={integrity.checkedAt}>
                {new Date(integrity.checkedAt).toLocaleTimeString('zh-CN', { hour12: false })} 检查
              </time>
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table" aria-label="图数据完整性规则">
              <thead>
                <tr><th scope="col">编号</th><th scope="col">完整性规则</th><th scope="col">异常数</th><th scope="col">判定</th></tr>
              </thead>
              <tbody>
                {integrity.rules.map((rule) => (
                  <tr key={rule.ruleId}>
                    <td><code>{rule.ruleId}</code></td>
                    <td>
                      {rule.name}
                      {rule.samples.length > 0 && (
                        <details className="diagnostics-samples">
                          <summary>查看异常样例</summary>
                          <ul>{rule.samples.map((sample, index) => <li key={index}><code>{sample}</code></li>)}</ul>
                        </details>
                      )}
                    </td>
                    <td className={rule.passed ? '' : 'diagnostics-violation'}>{rule.violationCount}</td>
                    <td><span className={`badge ${rule.passed ? 'badge-on' : 'badge-danger'}`}>{rule.passed ? '通过' : '异常'}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {integrity.constraints.length > 0 && (
            <details className="diagnostics-constraints">
              <summary><Database size={15} aria-hidden="true" /> {integrity.constraints.length} 项唯一性约束</summary>
              <ul>{integrity.constraints.map((constraint) => <li key={constraint}><code>{constraint}</code></li>)}</ul>
            </details>
          )}
        </section>
      )}
      <div className="diagnostics-footer">
        <Link to="/graph" className="btn btn-secondary btn-sm">
          <GitBranch size={16} aria-hidden="true" /> 查看交换图谱 <ArrowRight size={15} aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
};
