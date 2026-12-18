/**
 * Meeting Loader for Event Detail Page
 * Fetches and displays meetings timeline for an event
 */

async function loadMeetings(eventId) {
    const container = document.getElementById('meetingsContainer');

    try {
        // Fetch meetings for this event
        const response = await fetch(`/planner/api/meetings?event_id=${eventId}`);
        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error || 'Failed to load meetings');
        }

        const meetings = data.meetings;

        // Update badge
        document.getElementById('meetingsBadge').textContent = meetings.length;

        if (meetings.length === 0) {
            // Empty state
            container.innerHTML = `
                <div class="row">
                    <div class="col-12">
                        <div class="alert alert-info">
                            <i class="bi bi-info-circle"></i> <strong>Quick Tip:</strong>
                            Upload meeting notes to automatically extract action items and generate task proposals!
                        </div>
                    </div>
                </div>

                <div class="card">
                    <div class="card-body text-center py-5">
                        <i class="bi bi-journal-text" style="font-size: 4rem; color: var(--planner-primary); opacity: 0.3;"></i>
                        <h5 class="mt-3">No meeting notes yet for this event</h5>
                        <p class="text-muted mb-4">Upload your first meeting notes to get AI-powered insights and task suggestions</p>
                        <button class="btn btn-planner" onclick="openMeetingUpload()">
                            <i class="bi bi-upload"></i> Upload Meeting Notes
                        </button>
                        <a href="/planner/meetings" class="btn btn-outline-secondary ms-2">
                            <i class="bi bi-list"></i> View All Meetings
                        </a>
                    </div>
                </div>
            `;
        } else {
            // Show meetings list with timeline
            let meetingsHTML = `
                <div class="row mb-3">
                    <div class="col">
                        <div class="alert alert-success">
                            <i class="bi bi-check-circle"></i> <strong>${meetings.length}</strong> meeting${meetings.length > 1 ? 's' : ''} recorded for this event
                        </div>
                    </div>
                </div>

                <div class="row g-4">
                    <div class="col-md-8">
                        <!-- Meeting Timeline -->
                        <div class="card">
                            <div class="card-header bg-white">
                                <h5 class="mb-0"><i class="bi bi-clock-history"></i> Meeting Timeline</h5>
                            </div>
                            <div class="card-body">
                                <div class="timeline">
            `;

            meetings.forEach((meeting, index) => {
                const statusBadge = meeting.processed
                    ? '<span class="badge bg-success"><i class="bi bi-check-circle"></i> Processed</span>'
                    : '<span class="badge bg-warning"><i class="bi bi-clock"></i> Pending</span>';

                const typeIcon = {
                    'client': 'bi-person',
                    'vendor': 'bi-shop',
                    'internal': 'bi-people',
                    'site_visit': 'bi-geo-alt',
                    'planning': 'bi-calendar-check'
                }[meeting.meeting_type] || 'bi-journal-text';

                meetingsHTML += `
                    <div class="timeline-item mb-4 pb-4 ${index < meetings.length - 1 ? 'border-bottom' : ''}">
                        <div class="d-flex">
                            <div class="timeline-marker me-3">
                                <div class="rounded-circle text-white d-flex align-items-center justify-content-center"
                                     style="width: 40px; height: 40px; background: var(--planner-primary);">
                                    <i class="bi ${typeIcon}"></i>
                                </div>
                            </div>
                            <div class="flex-grow-1">
                                <div class="d-flex justify-content-between align-items-start mb-2">
                                    <div>
                                        <h6 class="mb-1">${meeting.title}</h6>
                                        <small class="text-muted">
                                            ${meeting.meeting_date || 'No date'} | ${meeting.meeting_type || 'General'}
                                        </small>
                                    </div>
                                    ${statusBadge}
                                </div>
                                ${meeting.ai_summary ? `<p class="text-muted small mb-2">${meeting.ai_summary}</p>` : ''}
                                <div class="d-flex gap-3 small">
                                    <span><i class="bi bi-lightbulb text-warning"></i> ${meeting.task_proposals_count} proposals</span>
                                    <span><i class="bi bi-check-circle text-success"></i> ${meeting.approved_proposals_count} approved</span>
                                </div>
                                <a href="/planner/meetings/${meeting.id}/detail" class="btn btn-sm btn-outline-primary mt-2">
                                    <i class="bi bi-eye"></i> View Details
                                </a>
                            </div>
                        </div>
                    </div>
                `;
            });

            meetingsHTML += `
                                </div>
                            </div>
                        </div>
                    </div>

                    <div class="col-md-4">
                        <!-- Stats -->
                        <div class="card mb-3">
                            <div class="card-body">
                                <h6 class="text-muted mb-3">Meeting Stats</h6>
                                <div class="d-flex justify-content-between mb-2">
                                    <span>Total Meetings</span>
                                    <strong>${meetings.length}</strong>
                                </div>
                                <div class="d-flex justify-content-between mb-2">
                                    <span>Processed</span>
                                    <strong>${meetings.filter(m => m.processed).length}</strong>
                                </div>
                                <div class="d-flex justify-content-between mb-2">
                                    <span>Total Proposals</span>
                                    <strong>${meetings.reduce((sum, m) => sum + m.task_proposals_count, 0)}</strong>
                                </div>
                                <div class="d-flex justify-content-between">
                                    <span>Tasks Created</span>
                                    <strong class="text-success">${meetings.reduce((sum, m) => sum + m.approved_proposals_count, 0)}</strong>
                                </div>
                            </div>
                        </div>

                        <div class="card">
                            <div class="card-body text-center">
                                <button class="btn btn-planner w-100" onclick="openMeetingUpload()">
                                    <i class="bi bi-plus-circle"></i> Add Another Meeting
                                </button>
                                <a href="/planner/meetings" class="btn btn-outline-secondary w-100 mt-2">
                                    <i class="bi bi-list"></i> View All Meetings
                                </a>
                            </div>
                        </div>
                    </div>
                </div>
            `;

            container.innerHTML = meetingsHTML;
        }

        return true;

    } catch (error) {
        console.error('Error loading meetings:', error);
        container.innerHTML = `
            <div class="alert alert-danger">
                <i class="bi bi-exclamation-triangle"></i> Error loading meetings: ${error.message}
            </div>
        `;
        return false;
    }
}
