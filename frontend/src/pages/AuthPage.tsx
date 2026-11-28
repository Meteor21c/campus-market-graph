import React, { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { LogIn, Sparkles, UserPlus } from 'lucide-react';
import { ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';

const DEMO_ACCOUNTS = [
  { studentNo: '20260101', label: '甲同学（林晨）', note: '持有计算器（三人环起点）' },
  { studentNo: '20260102', label: '乙同学（陈宇）', note: '持有路由器 + 下架耳机' },
  { studentNo: '20260103', label: '丙同学（周宁）', note: '持有教材（闭合三人环关键）' },
  { studentNo: '20260104', label: '丁同学（苏晴）', note: '持有机械键盘（双人互换）' },
];

export const AuthPage: React.FC = () => {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const nextPath = searchParams.get('next') || '/mine';

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [studentNo, setStudentNo] = useState('');
  const [name, setName] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);

    if (!studentNo.trim()) {
      setError('请输入学号');
      return;
    }
    if (mode === 'register' && !name.trim()) {
      setError('请输入姓名');
      return;
    }
    if (mode === 'register' && password.length < 8) {
      setError('口令长度至少为 8 位');
      return;
    }

    setSubmitting(true);
    try {
      if (mode === 'register') {
        await register(studentNo.trim(), name.trim(), password);
        await login(studentNo.trim(), password);
        navigate(nextPath, { replace: true });
      } else {
        await login(studentNo.trim(), password);
        navigate(nextPath, { replace: true });
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '操作失败，请重试');
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (demoNo: string) => {
    setError(null);
    setInfo(null);
    setSubmitting(true);
    try {
      await login(demoNo, 'password123');
      navigate(nextPath, { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '演示账号登录失败');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ maxWidth: 480, margin: '12px auto' }}>
      <div className="card card-padded">
        <div style={{ display: 'flex', gap: 8, marginBottom: 18 }}>
          <button
            type="button"
            className={`btn ${mode === 'login' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode('login');
              setError(null);
            }}
          >
            <LogIn size={15} />
            <span>学生登录</span>
          </button>
          <button
            type="button"
            className={`btn ${mode === 'register' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode('register');
              setError(null);
            }}
          >
            <UserPlus size={15} />
            <span>新学号注册</span>
          </button>
        </div>

        {error && (
          <div className="alert alert-danger" role="alert">
            <span>{error}</span>
          </div>
        )}
        {info && (
          <div className="alert alert-success" role="status">
            <span>{info}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="field-group">
            <label htmlFor="auth-no" className="field-label">
              学号 *
            </label>
            <input
              id="auth-no"
              className="input"
              type="text"
              placeholder="例如：20260101"
              value={studentNo}
              onChange={(e) => setStudentNo(e.target.value)}
              autoComplete="username"
            />
          </div>

          {mode === 'register' && (
            <div className="field-group">
              <label htmlFor="auth-name" className="field-label">
                姓名 *
              </label>
              <input
                id="auth-name"
                className="input"
                type="text"
                placeholder="例如：林晨"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
          )}

          <div className="field-group">
            <label htmlFor="auth-pwd" className="field-label">
              登录口令 {mode === 'register' ? '（至少 8 位）*' : '*'}
            </label>
            <input
              id="auth-pwd"
              className="input"
              type="password"
              placeholder={mode === 'register' ? '至少 8 位字符' : '请输入口令'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? '正在提交…' : mode === 'login' ? '登录校园集市' : '注册并进入'}
          </button>
        </form>
      </div>

      <section className="card card-padded" style={{ marginTop: 16 }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            fontWeight: 600,
            marginBottom: 8,
            color: '#1e40af',
          }}
        >
          <Sparkles size={15} />
          <span>课堂演示账号一键登录（默认口令：password123）</span>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {DEMO_ACCOUNTS.map((acc) => (
            <button
              key={acc.studentNo}
              type="button"
              className="btn btn-secondary btn-sm"
              style={{ justifyContent: 'space-between', width: '100%' }}
              disabled={submitting}
              onClick={() => quickLogin(acc.studentNo)}
            >
              <span>
                <strong>{acc.label}</strong>（{acc.studentNo}）
              </span>
              <span style={{ color: '#64748b', fontSize: 12 }}>{acc.note}</span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
};
