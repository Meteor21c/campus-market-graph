import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AuthProvider } from './context/AuthContext';
import { AuthPage } from './pages/AuthPage';
import { DiagnosticsPage } from './pages/DiagnosticsPage';
import { GraphExplorerPage } from './pages/GraphExplorerPage';
import { ListingDetailPage } from './pages/ListingDetailPage';
import { MarketPage } from './pages/MarketPage';
import { MatchPage } from './pages/MatchPage';
import { MyListingsPage } from './pages/MyListingsPage';

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<MarketPage />} />
            <Route path="/market" element={<MarketPage />} />
            <Route path="/listings/:id" element={<ListingDetailPage />} />
            <Route path="/match" element={<MatchPage />} />
            <Route path="/graph" element={<GraphExplorerPage />} />
            <Route path="/mine" element={<MyListingsPage />} />
            <Route path="/auth" element={<AuthPage />} />
            <Route path="/diagnostics" element={<DiagnosticsPage />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
