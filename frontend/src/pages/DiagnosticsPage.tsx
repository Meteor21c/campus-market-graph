import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  Database,
  PlayCircle,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import type { HealthResponse, IntegrityReport } from '../types/api';

export const DiagnosticsPage: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [integrity, setIntegrity] = useState<IntegrityReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, rep] = await Promise.all([apiClient.getHealth(), apiClient.getIntegrity()]);
      setHealth(h);
      setIntegrity(rep);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '体检接口调用失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const runScenario = async (scenario: 'default' | 'before_bing' | 'two_cycle_bonus') => {
    setBusyAction(scenario);
    setNotice(null);
    setError(null);
    try {
      const res = await apiClient.switchDemoScenario(scenario);
      setNotice(String(res.note || '演示场景切换成功'));
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '切换演示场景失败');
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">图数据体检与演示控制台</h1>
          <p className="page-subtitle">
            实时校验 Neo4j 连通性、唯一约束与需求分析规定的 R1–R7 图完整性规则，并支持课堂演示剧本一键切换。
          </p>
        </div>
        <button type="button" className="btn btn-secondary btn-sm" onClick={loadAll} disabled={loading}>
          <RefreshCw size={14} />
          <span>重新体检</span>
        </button>
      </div>

      {notice && (
        <div className="alert alert-success" role="status">
          <CheckCircle2 size={18} />
          <span>{notice}</span>
        </div>
      )}
      {error && (
        <div className="alert alert-danger" role="alert">
          <XCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {/* 健康状态概览 */}
      {health && (
        <section className="card card-padded" style={{ marginBottom: 18 }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: 10,
              marginBottom: 12,
            }}
          >
            <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 8 }}>
              <Database size={17} />
              <span>Neo4j 图数据库运行状态</span>
            </h2>
            <span className="badge badge-on">Bolt 已连接 · {health.neo4j.latencyMs} ms</span>
          </div>

          <div className="hero-metrics">
            <div className="metric-chip">
              <div className="metric-value" style={{ fontSize: 17 }}>
                {health.neo4j.version}
              </div>
              <div className="metric-label">Neo4j 版本（{health.neo4j.edition}）</div>
            </div>
            <div className="metric-chip">
              <div className="metric-value">{integrity?.counts.students ?? 0}</div>
              <div className="metric-label">学生节点</div>
            </div>
            <div className="metric-chip">
              <div className="metric-value">
                {integrity?.counts.onShelfListings ?? 0} / {integrity?.counts.listings ?? 0}
              </div>
              <div className="metric-label">在架 / 总发布单</div>
            </div>
            <div className="metric-chip">
              <div className="metric-value">{integrity?.counts.canGiveEdges ?? 0}</div>
              <div className="metric-label">CAN_GIVE 关系数</div>
            </div>
            <div className="metric-chip">
              <div className="metric-value">{integrity?.constraints.length ?? 0}</div>
              <div className="metric-label">唯一性约束</div>
            </div>
          </div>
        </section>
      )}

      {/* R1-R7 完整性体检表 */}
      {integrity && (
        <section className="card card-padded" style={{ marginBottom: 18 }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 10,
              flexWrap: 'wrap',
              marginBottom: 12,
            }}
          >
            <h2 style={{ margin: 0, fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 8 }}>
              <ShieldCheck size={17} />
              <span>图数据完整性规则核查（R1–R7）</span>
            </h2>
            <span className={`badge ${integrity.ok ? 'badge-on' : 'badge-danger'}`}>
              {integrity.ok ? '全部通过（非法/遗漏/重复边均为 0）' : '存在异常项，请检查'}
            </span>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>编号</th>
                  <th>完整性规则</th>
                  <th>异常计数</th>
                  <th>判定</th>
                </tr>
              </thead>
              <tbody>
                {integrity.rules.map((rule) => (
                  <tr key={rule.ruleId}>
                    <td>
                      <strong>{rule.ruleId}</strong>
                    </td>
                    <td>{rule.name}</td>
                    <td>{rule.violationCount}</td>
                    <td>
                      <span className={`badge ${rule.passed ? 'badge-on' : 'badge-danger'}`}>
                        {rule.passed ? '通过' : '不通过'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* 课堂演示剧本快捷切换 */}
      <section className="card card-padded">
        <h2 style={{ margin: '0 0 8px', fontSize: 16, display: 'inline-flex', alignItems: 'center', gap: 8 }}>
          <PlayCircle size={17} />
          <span>课堂演示剧本一键切换</span>
        </h2>
        <p style={{ margin: '0 0 14px', fontSize: 14, color: '#475569' }}>
          便于在课程汇报现场复现“初始无闭环 + 缺口提示 → 丙上架形成三人闭环 → 乙耳机上架形成双人闭环 → 下架后方案消失”的完整联动链路。
        </p>

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={busyAction !== null}
            onClick={() => runScenario('default')}
          >
            <RotateCcw size={14} />
            <span>恢复标准演示态（7人/9单/含双人+三人环）</span>
          </button>
          <button
            type="button"
            className="btn btn-warning btn-sm"
            disabled={busyAction !== null}
            onClick={() => runScenario('before_bing')}
          >
            <span>切换演示开场态（丙教材暂下架 → 甲触发缺口提示）</span>
          </button>
          <button
            type="button"
            className="btn btn-success btn-sm"
            disabled={busyAction !== null}
            onClick={() => runScenario('two_cycle_bonus')}
          >
            <span>切换扩展态（乙耳机上架 → 甲同时有双/三人环）</span>
          </button>
          <Link to="/match?listing=L001&size=3" className="btn btn-secondary btn-sm">
            去查看甲的计算器匹配结果 →
          </Link>
        </div>
      </section>
    </div>
  );
};
