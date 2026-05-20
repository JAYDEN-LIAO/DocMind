import React, { useState, useEffect } from 'react'
import { Table, Button, Space, Tag, Popconfirm, message, Card, Typography, Input } from 'antd'
import { DeleteOutlined, ReloadOutlined, HistoryOutlined, SearchOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { documentApi } from '../services/api'

const { Title } = Typography

function DocumentList() {
  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(false)
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20, total: 0 })
  const [searchText, setSearchText] = useState('')
  const navigate = useNavigate()

  const fetchDocuments = async (page = 1, pageSize = 20) => {
    setLoading(true)
    try {
      const response = await documentApi.list(page, pageSize)
      const data = response.data

      // 处理分页响应
      if (data.items) {
        setDocuments(data.items)
        setPagination({
          current: data.page,
          pageSize: data.page_size,
          total: data.total,
        })
      } else {
        // 兼容非分页格式
        setDocuments(Array.isArray(data) ? data : [])
        setPagination({ current: 1, pageSize: 20, total: Array.isArray(data) ? data.length : 0 })
      }
    } catch (error) {
      message.error('加载文档列表失败')
      console.error(error)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchDocuments()
  }, [])

  const handleDelete = async (docId) => {
    try {
      await documentApi.delete(docId)
      message.success('删除成功')
      fetchDocuments(pagination.current, pagination.pageSize)
    } catch (error) {
      message.error('删除失败')
    }
  }

  const handleTableChange = (newPagination) => {
    fetchDocuments(newPagination.current, newPagination.pageSize)
  }

  const columns = [
    {
      title: '文档ID',
      dataIndex: 'doc_id',
      key: 'doc_id',
      width: 180,
      ellipsis: true,
    },
    {
      title: '文件名',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (text) => text ? new Date(text).toLocaleString('zh-CN') : '-',
    },
    {
      title: '版本',
      dataIndex: 'version_number',
      key: 'version_number',
      width: 80,
      render: (text, record) => (
        <Tag color="blue">v{text || 1}</Tag>
      ),
    },
    {
      title: '操作',
      key: 'action',
      width: 200,
      render: (_, record) => (
        <Space size="small">
          <Button
            type="link"
            icon={<HistoryOutlined />}
            onClick={() => navigate(`/versions/${record.doc_id}`)}
          >
            历史
          </Button>
          <Popconfirm
            title="确定删除此文档？"
            onConfirm={() => handleDelete(record.doc_id)}
            okText="确定"
            cancelText="取消"
          >
            <Button type="link" danger icon={<DeleteOutlined />}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ]

  // 过滤搜索
  const filteredDocs = searchText
    ? documents.filter(d =>
        d.doc_id?.toLowerCase().includes(searchText.toLowerCase()) ||
        d.name?.toLowerCase().includes(searchText.toLowerCase())
      )
    : documents

  return (
    <div style={{ padding: '0 24px' }}>
      <Card
        style={{ borderRadius: '8px' }}
        title={
          <Title level={4} style={{ margin: 0 }}>文档列表</Title>
        }
      >
        <div style={{ marginBottom: 16, display: 'flex', gap: 12 }}>
          <Input
            placeholder="搜索文档ID或文件名"
            prefix={<SearchOutlined />}
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            style={{ width: 300 }}
            allowClear
          />
          <Button
            icon={<ReloadOutlined />}
            onClick={() => fetchDocuments(pagination.current, pagination.pageSize)}
          >
            刷新
          </Button>
        </div>

        <Table
          columns={columns}
          dataSource={filteredDocs}
          rowKey="doc_id"
          loading={loading}
          pagination={{
            ...pagination,
            showSizeChanger: true,
            showQuickJumper: true,
            showTotal: (total) => `共 ${total} 条`,
          }}
          onChange={handleTableChange}
          style={{ marginTop: 16 }}
        />
      </Card>
    </div>
  )
}

export default DocumentList