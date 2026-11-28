import React from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  GitBranch,
  LogIn,
  LogOut,
  Network,
  Package,
  Repeat2,
  Store,
  User,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const handleLogout = async () => {
    await logout();
    if (location.pathname === '/mine') {
      navigate('/auth?next=/mine');
    }
  };

  return (
    <div className="app-shell">
      <header className="top-nav">
        <div className="top-nav-inner">
          <Link to="/" className="brand-link">
            <span className="brand-icon" aria-hidden="true">
              <Repeat2 size={19} />
            </span>
            <span>校园集市</span>
            <span className="brand-sub">· 图数据库交换匹配系统</span>
          </Link>

          <nav className="nav-links" aria-label="主导航">
            <NavLink to="/" end className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>
              <Store size={15} />
              <span>集市</span>
            </NavLink>
            <NavLink
              to="/match"
              className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
            >
              <GitBranch size={15} />
              <span>找交换</span>
            </NavLink>
            <NavLink
              to="/graph"
              className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
            >
              <Network size={15} />
              <span>图谱全景</span>
            </NavLink>
            <NavLink
              to="/mine"
              className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
            >
              <Package size={15} />
              <span>我的发布</span>
            </NavLink>
            <NavLink
              to="/diagnostics"
              className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
            >
              <Activity size={15} />
              <span>图数据体检</span>
            </NavLink>
          </nav>

          <div className="nav-user">
            {user ? (
              <>
                <span className="user-pill" title={`学号：${user.studentNo}`}>
                  <User size={14} />
                  <span>{user.name}</span>
                </span>
                <button type="button" className="btn btn-ghost btn-sm" onClick={handleLogout}>
                  <LogOut size={14} />
                  <span>登出</span>
                </button>
              </>
            ) : (
              <Link
                to={`/auth?next=${encodeURIComponent(location.pathname + location.search)}`}
                className="btn btn-primary btn-sm"
              >
                <LogIn size={14} />
                <span>登录 / 注册</span>
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="main-content">{children}</main>

      <footer className="app-footer">
        校园集市 · 电子科技大学《数据库新技术实验》课程项目 · 基于 Neo4j 图数据库与 Cypher 闭环匹配
      </footer>
    </div>
  );
};
