import React, { useState } from 'react'
import { Card, Upload, Button, message, Progress, Typography, Alert } from 'antd'
import { UploadOutlined, InboxOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { documentApi } from '../services/api'

const { Title, Text } = Typography
const { Dragger } = Upload

function DocumentUpload() {
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [fileList, setFileList] = useState([])
  const navigate = useNavigate()

  const handleUpload = async (file) => {
    // 检查文件类型
    const allowedTypes = ['.pdf', '.docx', '.doc']
    const ext = '.' + file.name.split('.').pop().toLowerCase()
    if (!allowedTypes.includes(ext)) {
      message.error('仅支持 PDF、Word 文档')
      return false
    }

    // 检查文件大小 (50MB)
    if (file.size > 50 * 1024 * 1024) {
      message.error('文件大小不能超过 50MB')
      return false
    }

    setUploading(true)
    setProgress(0)

    try {
      const response = await documentApi.upload(file, setProgress)

      message.success({
        content: `文档 "${file.name}" 上传成功！`,
        duration: 3,
      })

      setFileList([])
      setTimeout(() => navigate('/documents'), 1500)
    } catch (error) {
      const errorMsg = error.response?.data?.detail || '上传失败'
      message.error(errorMsg)
      setUploading(false)
    }

    return false // 阻止默认上传行为
  }

  const beforeUpload = (file) => {
    setFileList([file])
    handleUpload(file)
    return false
  }

  const uploadProps = {
    name: 'file',
    multiple: false,
    fileList,
    beforeUpload,
    showUploadList: false,
    accept: '.pdf,.docx,.doc',
  }

  return (
    <div style={{ padding: '0 24px', maxWidth: 800, margin: '0 auto' }}>
      <Card
        style={{ borderRadius: '8px' }}
        title={<Title level={4} style={{ margin: 0 }}>上传文档</Title>}
      >
        <Alert
          message="支持格式"
          description="PDF、Word 文档 (.pdf, .docx, .doc)，单文件最大 50MB"
          type="info"
          showIcon
          style={{ marginBottom: 24 }}
        />

        <Dragger {...uploadProps} disabled={uploading}>
          <p className="ant-upload-drag-icon">
            <InboxOutlined style={{ fontSize: 48, color: '#1890ff' }} />
          </p>
          <p className="ant-upload-text" style={{ fontSize: 16 }}>
            {uploading ? '上传中...' : '点击或拖拽文件到此区域上传'}
          </p>
          <p className="ant-upload-hint" style={{ color: '#999' }}>
            上传完成后会自动跳转到文档列表
          </p>
        </Dragger>

        {uploading && (
          <div style={{ marginTop: 24 }}>
            <Text>上传进度：</Text>
            <Progress percent={progress} status="active" />
          </div>
        )}

        <div style={{ marginTop: 24 }}>
          <Button
            type="primary"
            icon={<UploadOutlined />}
            onClick={() => document.querySelector('.ant-upload input').click()}
            disabled={uploading}
          >
            选择文件
          </Button>
        </div>
      </Card>
    </div>
  )
}

export default DocumentUpload