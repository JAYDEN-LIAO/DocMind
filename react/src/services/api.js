import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
})

// 文档管理
export const documentApi = {
  list: (page = 1, pageSize = 20) =>
    api.get('/documents', { params: { page, page_size: pageSize } }),

  upload: (file, onProgress) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/documents/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total)
          onProgress(percent)
        }
      },
    })
  },

  get: (docId) =>
    api.get(`/documents/${docId}`),

  delete: (docId) =>
    api.delete(`/documents/${docId}`),

  update: (docId, file, onProgress) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post(`/documents/${docId}/update`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total)
          onProgress(percent)
        }
      },
    })
  },
}

// 问答
export const queryApi = {
  query: (question, docIds, maxHops = 2, asOf = null) =>
    api.post('/query', {
      question,
      doc_ids: docIds,
      max_hops: maxHops,
      as_of: asOf,
    }),

  simpleQuery: (question, docIds) =>
    api.post('/query/simple', null, {
      params: { question, doc_ids: docIds.join(',') },
    }),
}

// 管理API
export const adminApi = {
  getVersions: (docId, limit = 10) =>
    api.get(`/admin/versions/${docId}`, { params: { limit } }),

  compareVersions: (docId, fromVersion, toVersion) =>
    api.get(`/admin/versions/${docId}/compare`, {
      params: { from_version: fromVersion, to_version: toVersion },
    }),

  getStats: () =>
    api.get('/admin/stats'),
}

// 健康检查
export const healthApi = {
  check: () =>
    api.get('/health'),
}

export default api