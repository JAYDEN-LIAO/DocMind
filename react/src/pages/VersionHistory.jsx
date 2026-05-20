import React, { useState, useEffect } from 'react'
import { Card, Table, Tag, Button, Space, Typography, Timeline, Descriptions, message } from 'antd'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeftOutlined, ClockCircleOutlined } from '@ant-design/icons'
import { adminApi } from '../services/api'

const { Title, Text } = Typography

function VersionHistory() {
  const { docId } = useParams()
  const navigate = useNavigate()
  const [versions, setVersions] = useState([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (docId) {
      fetchVersions()
    }
  }, [docId])

  const fetchVersions = async () => {
    setLoading(true)
    try {
      const response = await adminApi.getVersions(docId, 50)
      setVersions(response.data.items || [])
    } catch (error) {
      message.error('加载版本历史失败')
    } finally {
      setLoading(false)
    }
  }

  const columns = [
    {
      title: '版本号',
      dataIndex: 'version_number',
      key: 'version_number',
      width: 100,
      render: (v) => <Tag color="blue">v{v}</Tag>,
    },
    {
      title: '版本ID',
      dataIndex: 'version_id',
      key: 'version_id',
      width: 200,
      ellipsis: true,
    },
    {
      title: '指纹',
      dataIndex: 'fingerprint',
      key: 'fingerprint',
      width: 150,
      ellipsis: true,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
      render: (text) => new Date(text).toLocaleString('zh-CN'),
    },
    {
      title: 'Chunk数',
      key: 'chunks',
      width: 120,
      render: (_, record) => (
        <Space direction="vertical" size={0}>
          <Text>总数：{record.total_chunk_count}</Text>
          <Text type="secondary">变更：{record.changed_chunk_count}</Text>
        </Space>
      ),
    },
  ]

  return (
    <div style={{ padding: '0 24px' }}>
      <Button
        type="link"
        icon={<ArrowLeftOutlined />}
        onClick={() => navigate('/documents')}
        style={{ marginBottom: 16, paddingLeft: 0 }}
      >
        返回文档列表
      </Button>

      <Card
        style={{ borderRadius: '8px' }}
        title={<Title level={4} style={{ margin: 0 }}>版本历史 - {docId}</Title>}
      >
        <Descriptions
          bordered
          size="small"
          column={3}
          style={{ marginBottom: 24 }}
        >
          <Descriptions.Item label="文档ID">{docId}</Descriptions.Item>
          <Descriptions.Item label="版本总数">{versions.length}</Descriptions.Item>
          <Descriptions.Item label="最新版本">
            {versions.length > 0 ? `v${versions[0].version_number}` : '-'}
          </Descriptions.Item>
        </Descriptions>

        <Table
          columns={columns}
          dataSource={versions}
          rowKey="version_id"
          loading={loading}
          pagination={false}
          style={{ marginTop: 16 }}
        />

        {versions.length > 0 && (
          <div style={{ marginTop: 24 }}>
            <Title level={5}>版本时间线</Title>
            <Timeline
              items={versions.map(v => ({
                color: 'blue',
                children: (
                  <div>
                    <Text strong>v{v.version_number}</Text>
                    <Text type="secondary" style={{ marginLeft: 8 }}>
                      {new Date(v.created_at).toLocaleString('zh-CN')}
                    </Text>
                    <div style={{ marginTop: 4 }}>
                      <Text type="secondary">
                        Chunk: {v.total_chunk_count} | 变更: {v.changed_chunk_count}
                      </Text>
                    </div>
                  </div>
                ),
              }))}
            />
          </div>
        )}
      </Card>
    </div>
  )
}

export default VersionHistory