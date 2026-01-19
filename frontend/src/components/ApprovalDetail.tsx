import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, CheckCircle, XCircle, Play } from 'lucide-react';
import { fetchApproval, approveAction, rejectAction, executeAction } from '../services/api';
import { format } from 'date-fns';

const ApprovalDetail: React.FC = () => {
  const { approvalId } = useParams<{ approvalId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [userRole, setUserRole] = useState<'agent' | 'manager' | 'admin'>('manager');

  const { data: approval, isLoading } = useQuery({
    queryKey: ['approval', approvalId],
    queryFn: () => fetchApproval(approvalId!),
    enabled: !!approvalId
  });

  const approveMutation = useMutation({
    mutationFn: () => approveAction(approvalId!, userRole),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approval', approvalId] });
      queryClient.invalidateQueries({ queryKey: ['approvals'] });
    }
  });

  const rejectMutation = useMutation({
    mutationFn: (reason: string) => rejectAction(approvalId!, reason, userRole),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approval', approvalId] });
      queryClient.invalidateQueries({ queryKey: ['approvals'] });
    }
  });

  const executeMutation = useMutation({
    mutationFn: () => executeAction(approvalId!, userRole),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approval', approvalId] });
      alert('Action executed successfully!');
    }
  });

  const handleApprove = () => {
    if (userRole === 'agent') {
      alert('Agents cannot approve actions.');
      return;
    }
    if (confirm('Approve this action?')) {
      approveMutation.mutate();
    }
  };

  const handleReject = () => {
    const reason = prompt('Rejection reason:');
    if (reason) {
      rejectMutation.mutate(reason);
    }
  };

  const handleExecute = () => {
    if (approval?.status !== 'approved') {
      alert('Action must be approved before execution.');
      return;
    }
    if (confirm('Execute this action in Salesforce?')) {
      executeMutation.mutate();
    }
  };

  if (isLoading) {
    return <div className="text-center py-12">Loading...</div>;
  }

  if (!approval) {
    return <div className="text-center py-12">Approval not found</div>;
  }

  return (
    <div className="space-y-6">
      <button
        onClick={() => navigate('/')}
        className="flex items-center text-gray-600 hover:text-gray-900"
      >
        <ArrowLeft className="w-4 h-4 mr-2" />
        Back to Dashboard
      </button>

      <div className="bg-white rounded-lg shadow">
        <div className="px-6 py-4 border-b border-gray-200">
          <div className="flex items-center justify-between">
            <h1 className="text-2xl font-bold text-gray-900">
              Approval Details
            </h1>
            <select
              value={userRole}
              onChange={(e) => setUserRole(e.target.value as any)}
              className="border border-gray-300 rounded-md px-3 py-2 text-sm"
            >
              <option value="agent">Agent</option>
              <option value="manager">Manager</option>
              <option value="admin">Admin</option>
            </select>
          </div>
        </div>

        <div className="p-6 space-y-6">
          {/* Status */}
          <div>
            <label className="text-sm font-medium text-gray-700">Status</label>
            <div className="mt-1">
              <span className={`px-3 py-1 rounded-full text-sm font-medium ${
                approval.status === 'approved' ? 'bg-green-100 text-green-800' :
                approval.status === 'rejected' ? 'bg-red-100 text-red-800' :
                approval.status === 'escalated' ? 'bg-red-100 text-red-800' :
                'bg-yellow-100 text-yellow-800'
              }`}>
                {approval.status.toUpperCase()}
              </span>
            </div>
          </div>

          {/* Action Type */}
          <div>
            <label className="text-sm font-medium text-gray-700">Action Type</label>
            <p className="mt-1 text-gray-900">{approval.action_type.replace('_', ' ').toUpperCase()}</p>
          </div>

          {/* Confidence */}
          <div>
            <label className="text-sm font-medium text-gray-700">Confidence Score</label>
            <div className="mt-1">
              <div className="flex items-center space-x-2">
                <div className="flex-1 bg-gray-200 rounded-full h-2">
                  <div
                    className={`h-2 rounded-full ${
                      approval.confidence >= 0.85 ? 'bg-green-600' :
                      approval.confidence >= 0.65 ? 'bg-yellow-600' :
                      'bg-red-600'
                    }`}
                    style={{ width: `${approval.confidence * 100}%` }}
                  />
                </div>
                <span className="text-sm text-gray-600">
                  {Math.round(approval.confidence * 100)}% ({approval.confidence_level})
                </span>
              </div>
            </div>
          </div>

          {/* Reasoning */}
          <div>
            <label className="text-sm font-medium text-gray-700">AI Reasoning</label>
            <p className="mt-1 text-gray-900 bg-gray-50 p-3 rounded">{approval.reasoning}</p>
          </div>

          {/* Parameters */}
          <div>
            <label className="text-sm font-medium text-gray-700">Action Parameters</label>
            <pre className="mt-1 text-sm bg-gray-50 p-3 rounded overflow-auto">
              {JSON.stringify(approval.parameters, null, 2)}
            </pre>
          </div>

          {/* SAP Context */}
          {approval.sap_context && (
            <div>
              <label className="text-sm font-medium text-gray-700">SAP Context</label>
              <div className="mt-1 bg-blue-50 p-3 rounded">
                {approval.sap_context.is_stale && (
                  <div className="text-xs text-yellow-600 mb-2">⚠️ Data may be stale</div>
                )}
                <pre className="text-sm overflow-auto">
                  {JSON.stringify(approval.sap_context.data, null, 2)}
                </pre>
              </div>
            </div>
          )}

          {/* Timestamps */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-sm font-medium text-gray-700">Created At</label>
              <p className="mt-1 text-sm text-gray-600">
                {format(new Date(approval.created_at), 'PPpp')}
              </p>
            </div>
            {approval.approved_at && (
              <div>
                <label className="text-sm font-medium text-gray-700">Approved At</label>
                <p className="mt-1 text-sm text-gray-600">
                  {format(new Date(approval.approved_at), 'PPpp')}
                </p>
              </div>
            )}
          </div>

          {/* Actions */}
          <div className="flex space-x-3 pt-4 border-t">
            {approval.status === 'pending' || approval.status === 'escalated' ? (
              <>
                {userRole !== 'agent' && (
                  <>
                    <button
                      onClick={handleApprove}
                      disabled={approveMutation.isPending}
                      className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700 disabled:opacity-50 flex items-center"
                    >
                      <CheckCircle className="w-4 h-4 mr-2" />
                      Approve
                    </button>
                    <button
                      onClick={handleReject}
                      disabled={rejectMutation.isPending}
                      className="px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 disabled:opacity-50 flex items-center"
                    >
                      <XCircle className="w-4 h-4 mr-2" />
                      Reject
                    </button>
                  </>
                )}
              </>
            ) : approval.status === 'approved' ? (
              <button
                onClick={handleExecute}
                disabled={executeMutation.isPending}
                className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 flex items-center"
              >
                <Play className="w-4 h-4 mr-2" />
                Execute in Salesforce
              </button>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ApprovalDetail;
