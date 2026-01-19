import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add role-based authorization header
const getAuthHeader = (role: string) => ({
  Authorization: `Role ${role}`,
});

export const fetchApprovals = async (type: 'pending' | 'escalated') => {
  const endpoint = type === 'pending' ? '/api/v1/approvals/pending' : '/api/v1/approvals/escalated';
  const response = await api.get(endpoint, {
    headers: getAuthHeader('manager'),
  });
  return response.data;
};

export const fetchApproval = async (approvalId: string) => {
  const response = await api.get(`/api/v1/approvals/${approvalId}`, {
    headers: getAuthHeader('manager'),
  });
  return response.data;
};

export const approveAction = async (approvalId: string, role: string) => {
  const response = await api.post(
    `/api/v1/approvals/${approvalId}/approve`,
    {},
    {
      headers: getAuthHeader(role),
    }
  );
  return response.data;
};

export const rejectAction = async (approvalId: string, reason: string, role: string) => {
  const response = await api.post(
    `/api/v1/approvals/${approvalId}/reject`,
    { rejection_reason: reason },
    {
      headers: getAuthHeader(role),
    }
  );
  return response.data;
};

export const executeAction = async (approvalId: string, role: string) => {
  const response = await api.post(
    `/api/v1/approvals/${approvalId}/execute`,
    {},
    {
      headers: getAuthHeader(role),
    }
  );
  return response.data;
};

export const processMessage = async (message: {
  message_id: string;
  channel: string;
  content: string;
  language?: string;
  customer_id?: string;
}) => {
  const response = await api.post('/api/v1/process-message', message, {
    headers: getAuthHeader('agent'),
  });
  return response.data;
};
