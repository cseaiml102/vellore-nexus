# 4. UI/UX Design System & Accessibility Specification

## 4.1 Provisional Academic Identity
Per institutional governance rules, official VIT logos/seals are **not** used. The provisional **Vellore Nexus** visual system uses:
- **Primary Ink / Navy:** `#12263A` (Contrast > 13:1 on white)
- **Accent Ochre:** `#B45309` (High-contrast focus rings & primary CTAs)
- **Paper Canvas / Surface:** `#F8F9FA` / `#FFFFFF` with `#D1D5DB` hairline borders
- **Typography:** System sans-serif UI stack paired with Georgia serif headings; zero decorative glassmorphism, excessive gradients, or stock illustrations.

## 4.2 WCAG 2.2 Level AA Conformance Controls
Verified against [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/) and [Deque WCAG 2.2 Guide](https://dequeuniversity.com/resources/wcag-2.2/):
- **2.4.11 Focus Not Obscured:** High-contrast 3px `#B45309` `:focus-visible` outlines and skip-to-main-content link.
- **2.5.7 Dragging Movements:** All task board status transitions use single-pointer buttons (`Mark Done`) — zero drag-only dependencies.
- **2.5.8 Target Size (Minimum):** All buttons and nav controls enforce `min-height: 36px` / `38px` (exceeding 24×24 CSS px floor).
- **3.2.6 Consistent Help:** Help & DPDP Governance links remain fixed in the top institutional bar and footer across all 25 views.
- **3.3.8 Accessible Authentication:** Login supports password managers and paste (`autocomplete="username"` / `"current-password"`), with zero cognitive CAPTCHA puzzles.

## 4.3 Complete 25-View Inventory
Landing (`#/`), Login (`#/login`), Register (`#/register`), Identity Verification Banner/Review (`#/dashboard`), Onboarding/Profile Editor (`#/settings`), Personalized Dashboard (`#/dashboard`), Opportunity Discovery (`#/discover`), Project Details (`#/projects/:id`), Project Creation (`#/projects/new`), Application Submission (embedded role drawer), Application Management (`#/applications`), Applicant Comparison (`#/projects/:id/applicants`), Talent Directory (`#/talent`), Student Profile (`#/profile/:id`), Faculty Directory (`#/research`), Research Opportunities (`#/research`), Team Workspace (`#/workspace/:id`), Messages (`#/messages`), Notifications (`#/notifications`), Saved Opportunities (`#/saved`), Completed Showcase (`#/showcase`), Settings & DPDP (`#/settings`), Help & Reporting (`#/help`), Department & University Admin (`#/admin`), plus Loading, Empty, Error, and 403 states.
