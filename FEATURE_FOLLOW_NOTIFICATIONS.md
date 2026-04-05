# SkillSwap Platform - Follow & Notifications Feature

## Summary of Changes

This implementation adds a complete follow system and notification feature to the SkillSwap platform, enabling users to follow each other and stay updated on activities like new followers, content purchases, and blog comments.

---

## 1. Database Models

### New Models Added to `app.py`:

#### Follow Model
- Tracks follower/following relationships between users
- `follower_id`: User who is following
- `following_id`: User being followed
- `created_at`: Timestamp of follow action
- Prevents self-follows and duplicate follows

#### Notification Model
- Stores all user notifications
- `user_id`: Recipient of the notification
- `notification_type`: 'follow', 'purchase', 'comment', etc.
- `related_user_id`: User who triggered the notification (optional)
- `related_content_id`: Associated content (optional)
- `related_blog_id`: Associated blog post (optional)
- `message`: Human-readable notification message
- `is_read`: Boolean to track read status
- `created_at`: Timestamp of notification

### User Model Updates
Added relationships and methods:
- `followers`: users following this user
- `following`: users this user follows
- `notifications`: notifications for this user
- `is_following(user)`: Check if following another user
- `follow(user)`: Follow a user and create notification
- `unfollow(user)`: Unfollow a user
- `get_followers_count()`: Get number of followers
- `get_following_count()`: Get number of following

---

## 2. New Routes

### Follow Routes (`/follow/<username>`, `/unfollow/<username>`)
- Allow users to follow/unfollow other users
- Prevent self-follows
- Create notifications when users are followed
- Redirect to profile after action

### Follower/Following Views
- `/followers/<username>`: View list of users following a profile
- `/following/<username>`: View list of users a profile is following
- Display user stats, points, and bio

### Notification Routes
- `/notifications`: View all notifications with filtering
- `/notifications/clear`: Clear all notifications
- Mark all notifications as read when viewed

### API Endpoints (AJAX)
- `POST /api/follow/<user_id>`: AJAX follow endpoint
- `POST /api/unfollow/<user_id>`: AJAX unfollow endpoint
- `GET /api/notifications`: Get unread notifications as JSON

---

## 3. Notification Triggers

Notifications are automatically created for:

1. **Follow**: When User A follows User B
   - User B receives: "{UserA} started following you!"

2. **Purchase**: When a user purchases content
   - Content author receives: "{User} purchased your content: {Title}"

3. **Comment**: When a user comments on a blog post
   - Blog author receives: "{User} commented on your blog post: {Title}"

---

## 4. Template Changes

### Profile Template (`profile.html`)
Added:
- Follower/Following stats with clickable links
- Follow/Unfollow button (hidden for own profile)
- Follow button shows "Following" state when already following

### Base Template (`base.html`)
Added:
- Notifications dropdown in navbar with bell icon
- Unread notification count badge (shows 1-99 or red badge)
- Dropdown lists recent unread notifications
- Links to view all notifications
- Clear all notifications option

### New Templates

**`notifications.html`**
- Full notifications page
- Lists all notifications with icons
- Color-coded by type (follow: green, purchase: gold, comment: blue)
- Timestamps for each notification
- Clear all button

**`followers.html`**
- Lists all followers of a user
- Shows follower avatars, points, bio
- Clickable links to follow/view profiles
- Empty state if no followers

**`following.html`**
- Lists all users that a profile is following
- Similar layout to followers.html
- Allows discovering who someone follows

---

## 5. UI/UX Features

### Sidebar Stats
- Followers count as clickable link
- Following count as clickable link
- Both with visual design matching the platform

### Notification Badge
- Red badge showing unread count (1-99)
- Appears only when unread exist
- Dynamically updates via polling

### Notification Dropdown
- Shows last 5 unread notifications
- Color-coded icons by type
- Timestamps for each notification
- "View All" link to full page
- "Clear All" option

### Profile Follow Button
- Primary button when not following
- Outline button when already following
- Hidden for own profile
- Shows correct state

---

## 6. JavaScript Enhancement

### Notification Polling (`static/js/main.js`)
- Polls `/api/notifications` every 30 seconds
- Updates notification badge dynamically
- Updates dropdown with latest notifications
- Color-coded notification icons
- Graceful error handling

### Functions
- `startNotifPolling()`: Initialize polling loop
- `getNotificationIcon(type)`: Return appropriate icon based on notification type

---

## 7. CSS Additions

### Profile Stats Section
```css
.profile-stats {
  display: flex;
  justify-content: space-around;
  padding: 1rem 0;
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
}

.stat-item {
  text-align: center;
  cursor: pointer;
  transition: all 0.2s;
}

.stat-item:hover {
  color: var(--accent);
  transform: translateY(-2px);
}
```

### Notification List Styling
- Card-based notification items
- Left border color-coding
- Hover effects for interactivity
- Clean, readable layout

---

## 8. Helper Functions

### Updated Functions
- `get_unread_count(user_id)`: Now counts unread Notification records
- `get_pending_notifications_count(user_id)`: Updated to use notifications
- `inject_notifications()`: Context processor for navbar display

---

## 9. Database Integrity

### Cascading Deletes
- When user is deleted: all follows and notifications are cascade deleted
- When content is deleted: related notifications are removed
- When blog post is deleted: related notifications are removed

### Unique Constraints
- Prevents duplicate follow relationships
- Self-follows are prevented in code logic

---

## 10. Features List

✅ Follow/Unfollow users
✅ View followers list
✅ View following list
✅ Follow notifications
✅ Purchase notifications
✅ Comment notifications
✅ Notification badge in navbar
✅ Notification dropdown with recent items
✅ Full notifications page
✅ Mark notifications as read
✅ Clear all notifications
✅ Real-time notification polling
✅ Prevent self-follows
✅ Prevent duplicate follows
✅ Mobile responsive design

---

## 11. Usage Examples

### For End Users:

1. **Navigate to a user's profile**
   - Click the Follow button to follow them
   - See follower/following counts

2. **Check notifications**
   - Click bell icon in navbar
   - See unread notifications
   - Click "View All" for full list

3. **View followers/following**
   - Click on follower count to see list
   - Click on following count to see who they follow

### For Developers:

1. **Create a follow relationship:**
   ```python
   current_user.follow(user_to_follow)
   ```

2. **Create a custom notification:**
   ```python
   notification = Notification(
       user_id=user.id,
       notification_type="custom_event",
       related_user_id=current_user.id,
       message="Custom message here"
   )
   db.session.add(notification)
   db.session.commit()
   ```

3. **Get unread count:**
   ```python
   unread = Notification.query.filter_by(user_id=user_id, is_read=False).count()
   ```

---

## 12. Files Modified

- `app.py` - Models, routes, and logic
- `templates/profile.html` - Follow button and stats
- `templates/base.html` - Notification dropdown
- `static/css/style.css` - Profile stats styling
- `static/js/main.js` - Notification polling

## 13. Files Created

- `templates/notifications.html` - Full notifications page
- `templates/followers.html` - Followers list view
- `templates/following.html` - Following list view

---

## 14. Future Enhancements

- Real-time notifications using WebSockets (SocketIO is already configured)
- Email notifications for important events
- Notification preferences/settings
- Activity feed showing followed users' activities
- Batch follow/bulk follow features
- Follow suggestions based on shared interests
- Notification threading/grouping
- Notification search and filtering

---

## 15. Testing Checklist

- [ ] Users can follow other users
- [ ] Users cannot follow themselves
- [ ] Users cannot follow the same person twice
- [ ] Users can unfollow others
- [ ] Follow notifications appear for the followed user
- [ ] Follower count updates correctly
- [ ] Following count updates correctly
- [ ] Notification dropdown shows unread count
- [ ] Notification dropdown updates every 30 seconds
- [ ] Clicking "View All" shows full notifications page
- [ ] All notifications marked as read on view
- [ ] Clear all notifications works
- [ ] Profile shows follow button for other users
- [ ] Profile shows "Following" state when following
- [ ] Profile hides follow button for own profile
- [ ] Followers list displays correctly
- [ ] Following list displays correctly
- [ ] Purchase notifications created
- [ ] Comment notifications created
- [ ] Mobile responsive on all devices

---

## 16. Configuration Notes

- Notification polling interval: 30 seconds (can be adjusted in `main.js`)
- Database uses SQLite (can be migrated to PostgreSQL/MySQL)
- No external API calls required
- No additional dependencies needed
