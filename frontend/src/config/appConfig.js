export const mock = import.meta.env.VITE_USE_MOCK === 'true';
export const statuses=['Submitted','Under Review','Assigned','In Progress','Resolved'];
export const priorities=['Low','Medium','High','Critical'];
export const homes={citizen:'/citizen/dashboard',central_admin:'/admin/dashboard',department_admin:'/department/dashboard'};
