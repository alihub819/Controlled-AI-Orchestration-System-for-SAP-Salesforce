import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { CheckCircle, XCircle, AlertTriangle, Clock } from 'lucide-react';
import { fetchApprovals, approveAction, rejectAction } from '../services/api';
import { format } from 'date-fns';

const Dashboard: React.FC = () => {
  const [userRole, setUserRole] = useState<'agent' | 'manager' | 'admin'>('manager');
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data: pendingApprovals, isLoading: pendingLoading } = useQuery({
    queryKey: ['approvals', 'pending'],
    queryFn: () => fetchApprovals('pending'),
    refetchInterval: 5000 // Refresh every 5 seconds
  });

  const { data: escalatedApprovals, isLoading: escalatedLoading } = useQuery({
    queryKey: ['approvals', 'escalated'],
    queryFn: () => fetchApprovals('escalated'),
    refetchInterval: 5000
  });

  const approveMutation = useMutation({
    mutationFn: (approvalId: string) => approveAction(approvalId, userRole),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals'] });
    }
  });

  const rejectMutation = useMutation({
    mutationFn: ({ approvalId, reason }: { approvalId: string; reason: string }) =>
      rejectAction(approvalId, reason, userRole),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['approvals'] });
    }
  });

  const handleApprove = (approvalId: string) => {
    if (userRole === 'agent') {
      alert('Agents cannot approve actions. Manager or Admin role required.');
      return;
    }
    if (confirm('Are you sure you want to approve this action?')) {
      approveMutation.mutate(approvalId);
    }
  };

  const handleReject = (approvalId: string) => {
    const reason = prompt('Please provide a reason for rejection:');
    if (reason) {
      rejectMutation.mutate({ approvalId, reason });
    }
  };

  const getConfidenceColor = (confidence: number) => {
    if (confidence >= 0.85) return 'text-green-600 bg-green-100';
    if (confidence >= 0.65) return 'text-yellow-600 bg-yellow-100';
    return 'text-red-600 bg-red-100';
  };

  const getConfidenceLabel = (confidence: number) => {
    if (confidence >= 0.85) return 'High';
    if (confidence >= 0.65) return 'Medium';
    return 'Low';
  };

  return (
    <div className="space-y-6">
      {/* Role Selector */}
      <div className="bg-white p-4 rounded-lg shadow">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Current Role:
        </label>
        <select
          value={userRole}
          onChange={(e) => setUserRole(e.target.value as any)}
          className="border border-gray-300 rounded-md px-3 py-2"
        >
          <option value="agent">Agent (View Only)</option>
          <option value="manager">Manager (Can Approve)</option>
          <option value="admin">Admin (Full Access)</option>
        </select>
      </div>

      {/* Pending Approvals */}
      <div className="bg-white rounded-lg shadow">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-xl font-semibold text-gray-900 flex items-center">
            <Clock className="w-5 h-5 mr-2 text-blue-600" />
            Pending Approvals
          </h2>
        </div>
        <div className="divide-y divide-gray-200">
          {pendingLoading ? (
            <div className="p-6 text-center text-gray-500">Loading...</div>
          ) : pendingApprovals && pendingApprovals.length > 0 ? (
            pendingApprovals.map((approval: any) => (
              <div key={approval.approval_id} className="p-6 hover:bg-gray-50">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center space-x-3 mb-2">
                      <h3 className="text-lg font-medium text-gray-900">
                        {approval.action_type.replace('_', ' ').toUpperCase()}
                      </h3>
                      <span className={`px-2 py-1 rounded text-xs font-medium ${getConfidenceColor(approval.confidence)}`}>
                        {getConfidenceLabel(approval.confidence)} ({Math.round(approval.confidence * 100)}%)
                      </span>
                    </div>
                    <p className="text-sm text-gray-600 mb-2">{approval.reasoning}</p>
                    <div className="text-xs text-gray-500">
                      Created: {format(new Date(approval.created_at), 'PPpp')}
                    </div>
                    <button
                      onClick={() => navigate(`/approvals/${approval.approval_id}`)}
                      className="mt-2 text-sm text-blue-600 hover:text-blue-800"
                    >
                      View Details →
                    </button>
                  </div>
                  <div className="flex space-x-2 ml-4">
                    {userRole !== 'agent' && (
                      <>
                        <button
                          onClick={() => handleApprove(approval.approval_id)}
                          disabled={approveMutation.isPending}
                          className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700 disabled:opacity-50 flex items-center"
                        >
                          <CheckCircle className="w-4 h-4 mr-1" />
                          Approve
                        </button>
                        <button
                          onClick={() => handleReject(approval.approval_id)}
                          disabled={rejectMutation.isPending}
                          className="px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 disabled:opacity-50 flex items-center"
                        >
                          <XCircle className="w-4 h-4 mr-1" />
                          Reject
                        </button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            ))
          ) : (
            <div className="p-6 text-center text-gray-500">No pending approvals</div>
          )}
        </div>
      </div>

      {/* Escalated Approvals */}
      <div className="bg-white rounded-lg shadow">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-xl font-semibold text-gray-900 flex items-center">
            <AlertTriangle className="w-5 h-5 mr-2 text-red-600" />
            Escalated (Requires Review)
          </h2>
        </div>
        <div className="divide-y divide-gray-200">
          {escalatedLoading ? (
            <div className="p-6 text-center text-gray-500">Loading...</div>
          ) : escalatedApprovals && escalatedApprovals.length > 0 ? (
            escalatedApprovals.map((approval: any) => (
              <div key={approval.approval_id} className="p-6 hover:bg-gray-50 bg-red-50">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center space-x-3 mb-2">
                      <h3 className="text-lg font-medium text-gray-900">
                        {approval.action_type.replace('_', ' ').toUpperCase()}
                      </h3>
                      <span className="px-2 py-1 rounded text-xs font-medium bg-red-100 text-red-800">
                        ESCALATED - Low Confidence
                      </span>
                    </div>
                    <p className="text-sm text-gray-600 mb-2">{approval.reasoning}</p>
                    <div className="text-xs text-gray-500">
                      Created: {format(new Date(approval.created_at), 'PPpp')}
                    </div>
                    <button
                      onClick={() => navigate(`/approvals/${approval.approval_id}`)}
                      className="mt-2 text-sm text-blue-600 hover:text-blue-800"
                    >
                      View Details →
                    </button>
                  </div>
                  <div className="flex space-x-2 ml-4">
                    {userRole !== 'agent' && (
                      <>
                        <button
                          onClick={() => handleApprove(approval.approval_id)}
                          disabled={approveMutation.isPending}
                          className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700 disabled:opacity-50 flex items-center"
                        >
                          <CheckCircle className="w-4 h-4 mr-1" />
                          Approve
                        </button>
                        <button
                          onClick={() => handleReject(approval.approval_id)}
                          disabled={rejectMutation.isPending}
                          className="px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 disabled:opacity-50 flex items-center"
                        >
                          <XCircle className="w-4 h-4 mr-1" />
                          Reject
                        </button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            ))
          ) : (
            <div className="p-6 text-center text-gray-500">No escalated approvals</div>
          )}
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
