import { Routes, Route, Navigate } from 'react-router-dom'
import { Layout } from 'antd'
import Sidebar from './components/Sidebar'
import DocumentList from './pages/DocumentList'
import DocumentUpload from './pages/DocumentUpload'
import QueryPage from './pages/QueryPage'
import VersionHistory from './pages/VersionHistory'

const { Header, Content } = Layout

function App() {
  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sidebar />
      <Layout style={{ marginLeft: 220 }}>
        <Header style={{ background: '#fff', padding: '0 24px', borderBottom: '1px solid #f0f0f0' }}>
          <h1 style={{ margin: 0, fontSize: '20px', lineHeight: '64px' }}>DocMind 文档智能系统</h1>
        </Header>
        <Content style={{ padding: '24px', background: '#f0f5ff' }}>
          <Routes>
            <Route path="/" element={<Navigate to="/documents" replace />} />
            <Route path="/documents" element={<DocumentList />} />
            <Route path="/upload" element={<DocumentUpload />} />
            <Route path="/query" element={<QueryPage />} />
            <Route path="/versions/:docId" element={<VersionHistory />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  )
}

export default App