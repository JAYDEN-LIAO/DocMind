import React from 'react'
import { Layout, Menu } from 'antd'
import { useNavigate, useLocation } from 'react-router-dom'
import {
  FileTextOutlined,
  UploadOutlined,
  SearchOutlined,
  HistoryOutlined
} from '@ant-design/icons'

const { Sider } = Layout

const menuItems = [
  {
    key: '/documents',
    icon: <FileTextOutlined />,
    label: '文档列表',
  },
  {
    key: '/upload',
    icon: <UploadOutlined />,
    label: '上传文档',
  },
  {
    key: '/query',
    icon: <SearchOutlined />,
    label: '智能问答',
  },
  {
    key: '/versions',
    icon: <HistoryOutlined />,
    label: '版本历史',
  },
]

function Sidebar() {
  const navigate = useNavigate()
  const location = useLocation()

  const selectedKey = location.pathname.startsWith('/versions')
    ? '/versions'
    : location.pathname

  return (
    <Sider
      width={220}
      style={{
        background: '#001529',
        overflow: 'auto',
        height: '100vh',
        position: 'fixed',
        left: 0,
        top: 0,
        bottom: 0,
      }}
    >
      <div
        style={{
          height: '64px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#fff',
          fontSize: '18px',
          fontWeight: 'bold',
          borderBottom: '1px solid rgba(255,255,255,0.1)',
        }}
      >
        DocMind
      </div>
      <Menu
        mode="inline"
        theme="dark"
        selectedKeys={[selectedKey]}
        items={menuItems}
        onClick={({ key }) => navigate(key)}
        style={{ borderRight: 0 }}
      />
    </Sider>
  )
}

export default Sidebar