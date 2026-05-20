import React, { useState, useEffect } from 'react'
import {
  Card, Input, Button, Select, Typography, Spin, Tag, Collapse,
  List, Avatar, Space, message, Empty
} from 'antd'
import {
  SearchOutlined, RobotOutlined, UserOutlined, LoadingOutlined,
  FileTextOutlined, TableOutlined, BarChartOutlined, DownOutlined
} from '@ant-design/icons'
import { documentApi, queryApi } from '../services/api'

const { Title, Text, Paragraph } = Typography
const { TextArea } = Input
const { Panel } = Collapse

const chunkTypeIcon = {
  text: <FileTextOutlined />,
  table: <TableOutlined />,
  chart: <BarChartOutlined />,
}

const chunkTypeColor = {
  text: '#1890ff',
  table: '#52c41a',
  chart: '#fa8c16',
}

function QueryPage() {
  const [documents, setDocuments] = useState([])
  const [selectedDocs, setSelectedDocs] = useState([])
  const [question, setQuestion] = useState('')
  const [maxHops, setMaxHops] = useState(2)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [searchLoading, setSearchLoading] = useState(false)

  useEffect(() => {
    fetchDocuments()
  }, [])

  const fetchDocuments = async () => {
    try {
      const response = await documentApi.list(1, 100)
      const data = response.data
      const docs = data.items || []
      setDocuments(docs.map(d => ({ label: d.name, value: d.doc_id })))
    } catch (error) {
      console.error('Failed to fetch documents:', error)
    }
  }

  const handleQuery = async () => {
    if (!question.trim()) {
      message.warning('请输入问题')
      return
    }

    if (selectedDocs.length === 0) {
      message.warning('请选择要查询的文档')
      return
    }

    setLoading(true)
    setResult(null)

    try {
      const response = await queryApi.query(question, selectedDocs, maxHops)
      setResult(response.data)
    } catch (error) {
      const errorMsg = error.response?.data?.detail || '查询失败'
      message.error(errorMsg)
    } finally {
      setLoading(false)
    }
  }

  const renderConfidence = (confidence) => {
    if (!confidence) return null
    const score = (confidence.score * 100).toFixed(0)
    const color = score >= 80 ? '#52c41a' : score >= 60 ? '#faad14' : '#f5222d'

    return (
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <Text>置信度：</Text>
        <Tag color={color} style={{ fontSize: 14 }}>{score}%</Tag>
        {confidence.reasons?.map((r, i) => (
          <Text key={i} type="secondary" style={{ fontSize: 12 }}>({r})</Text>
        ))}
      </div>
    )
  }

  const renderReasoningChain = (chain) => {
    if (!chain?.steps?.length) return null

    return (
      <Collapse
        ghost
        defaultActiveKey={['0']}
        expandIcon={({ isActive }) => <DownOutlined rotate={isActive ? 90 : 0} />}
      >
        <Panel header={<Text strong>推理过程（{chain.total_hops || chain.steps.length} 步）</Text>} key="0">
          {chain.steps.map((step, index) => (
            <Card
              key={index}
              size="small"
              style={{ marginBottom: 12, background: '#f5f5f5' }}
            >
              <Space direction="vertical" style={{ width: '100%' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <Text strong>步骤 {index + 1}：{step.sub_question?.text}</Text>
                  <Tag>{step.confidence?.toFixed(2) || 0}</Tag>
                </div>

                {step.partial_answer && (
                  <div style={{ background: '#fff', padding: 8, borderRadius: 4 }}>
                    <Text type="secondary">回答：</Text>
                    <Paragraph style={{ margin: '8px 0 0' }}>{step.partial_answer}</Paragraph>
                  </div>
                )}

                {step.retrieved_chunks?.length > 0 && (
                  <div>
                    <Text type="secondary" style={{ fontSize: 12 }}>引用来源：</Text>
                    <List
                      size="small"
                      dataSource={step.retrieved_chunks}
                      renderItem={(item) => (
                        <List.Item style={{ padding: '4px 0' }}>
                          <Space>
                            <Tag color={chunkTypeColor[item.chunk_id?.split('_')?.[2]] || 'blue'}>
                              {chunkTypeIcon[item.chunk_id?.split('_')?.[2]] || <FileTextOutlined />}
                            </Tag>
                            <Text type="secondary" style={{ fontSize: 12 }}>
                              [{item.chunk_id}] page {item.page}
                            </Text>
                          </Space>
                        </List.Item>
                      )}
                    />
                  </div>
                )}
              </Space>
            </Card>
          ))}
        </Panel>
      </Collapse>
    )
  }

  return (
    <div style={{ padding: '0 24px', maxWidth: 1200, margin: '0 auto' }}>
      <Card
        style={{ borderRadius: '8px', marginBottom: 24 }}
        title={<Title level={4} style={{ margin: 0 }}>智能问答</Title>}
      >
        <Space direction="vertical" style={{ width: '100%' }} size="large">
          <div>
            <Text strong style={{ display: 'block', marginBottom: 8 }}>选择文档</Text>
            <Select
              mode="multiple"
              placeholder="请选择要查询的文档"
              value={selectedDocs}
              onChange={setSelectedDocs}
              options={documents}
              style={{ width: '100%' }}
              maxTagCount={5}
            />
          </div>

          <div>
            <Text strong style={{ display: 'block', marginBottom: 8 }}>问题</Text>
            <TextArea
              placeholder="请输入您的问题，支持多跳推理..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              rows={3}
              maxLength={2000}
              showCount
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Space>
              <Text>最大跳数：</Text>
              <Select
                value={maxHops}
                onChange={setMaxHops}
                options={[
                  { label: '1跳（简单问题）', value: 1 },
                  { label: '2跳（推荐）', value: 2 },
                  { label: '3跳（复杂问题）', value: 3 },
                ]}
                style={{ width: 160 }}
              />
            </Space>

            <Button
              type="primary"
              icon={<SearchOutlined />}
              onClick={handleQuery}
              loading={loading}
              size="large"
              disabled={!question.trim() || selectedDocs.length === 0}
            >
              提问
            </Button>
          </div>
        </Space>
      </Card>

      {loading && (
        <Card style={{ borderRadius: '8px', textAlign: 'center', padding: 48 }}>
          <Spin indicator={<LoadingOutlined style={{ fontSize: 48 }} spin />} />
          <Text style={{ display: 'block', marginTop: 16 }}>正在分析问题并进行多跳推理...</Text>
        </Card>
      )}

      {result && !loading && (
        <>
          <Card
            style={{ borderRadius: '8px', marginBottom: 24 }}
            title={<Title level={5} style={{ margin: 0 }}>回答结果</Title>}
          >
            {renderConfidence(result.confidence)}
            <Paragraph
              style={{
                fontSize: 16,
                lineHeight: 1.8,
                marginTop: 16,
                background: '#f0f5ff',
                padding: 16,
                borderRadius: 8,
              }}
            >
              {result.answer}
            </Paragraph>

            {result.reasoning_chain && renderReasoningChain(result.reasoning_chain)}

            {result.citations?.length > 0 && (
              <div style={{ marginTop: 16 }}>
                <Text strong>引用来源：</Text>
                <List
                  size="small"
                  dataSource={result.citations}
                  renderItem={(item) => (
                    <List.Item style={{ padding: '8px 0' }}>
                      <Space>
                        <Tag color={chunkTypeColor[item.chunk_id?.split('_')?.[2]] || 'blue'}>
                          {chunkTypeIcon[item.chunk_id?.split('_')?.[2]] || <FileTextOutlined />}
                        </Tag>
                        <Text>
                          [{item.chunk_id}] page {item.page}: {item.excerpt}
                        </Text>
                      </Space>
                    </List.Item>
                  )}
                />
              </div>
            )}
          </Card>
        </>
      )}

      {!loading && !result && (
        <Card style={{ borderRadius: '8px', textAlign: 'center', padding: 48 }}>
          <RobotOutlined style={{ fontSize: 64, color: '#ccc' }} />
          <Text style={{ display: 'block', marginTop: 16, color: '#999' }}>
            选择文档并输入问题，开始智能问答
          </Text>
        </Card>
      )}
    </div>
  )
}

export default QueryPage