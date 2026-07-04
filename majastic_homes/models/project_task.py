# -*- coding: utf-8 -*-
#############################################################################
#    Alhodood Technologies.
#
#    Copyright (C) 2024-TODAY Alhodood Technologies(<https://www.alhodood.com>)
#    Author: Alhodood Technologies(<https://www.alhodood.com>)
#
#    You can modify it under the terms of the GNU Affero General Public License
#    (AGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License (AGPL v3) for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    (AGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################
from odoo import api, models, fields, _
from odoo.exceptions import UserError


class ProjectTask(models.Model):
    _inherit = 'project.task'

    sequence_code = fields.Char(
        string="Sequence"
    )
    crm_lead_id = fields.Many2one(
        'crm.lead',
        string="Crm"
    )
    _is_inspection_task = fields.Boolean(
        string="Inspection Task",
        default=False
    )
    _is_design_task = fields.Boolean(
        string="Design Task",
        default=False
    )
    is_completed = fields.Boolean(
        string='Complete',
        default=False
    )

    inspection_attachment_ids = fields.One2many(
        'inspection.attachment',
        'task_id',
        string="Inspection Attachment"
    )

    is_design_completed = fields.Boolean(
        string="Design Completed",
        default=False,
    )

    design_attachment_ids = fields.One2many(
        'design.attachment',
        'task_id',
        string="Design Attachment"
    )


    def action_completed_inspection(self):
        if not self.inspection_attachment_ids:
            raise UserError(_("Please Add Some Inspection Lines"))
        design_team = self.env['design.team.member'].search([('company_id','=',self.company_id.id)], limit=1)
        if not design_team:
            raise UserError(_("Please Configure the Design Team"))
        sequence_est_task = self.env['ir.sequence'].next_by_code(
            'project.task.design')
        project_task = self.env['project.task'].create({
            'name': 'Design For - ' + self.crm_lead_id.job_name,
            'sequence_code': sequence_est_task,
            'user_ids': [(6, 0, [design_team.team_manager_id.id])],
            'partner_id': self.partner_id.id,
            '_is_design_task': True,
            '_is_inspection_task': False,
            'project_id': self.project_id.id,
            'description': self.description,
            'date_deadline': self.date_deadline,
            'crm_lead_id': self.crm_lead_id.id,
            'company_id': self.company_id.id
        })
        self.is_completed = True
        self.state = '1_done'
        self.crm_lead_id.quotation_type = 'design_review'

    def action_completed_design(self):
        if not self.design_attachment_ids:
            raise UserError(_("Please Add Some Design Lines"))
        self.is_design_completed = True
        self.state = '1_done'
        self.crm_lead_id.quotation_type = 'design_completed'
        self.crm_lead_id.drawing_completed = True
        if self.crm_lead_id.user_id.partner_id.email:
            base_url = self.env['ir.config_parameter'].sudo().get_param(
                'web.base.url')
            record_url = f"{base_url}/web#id={self.crm_lead_id.id}&model={self.crm_lead_id._name}&view_type=form"
            body_html = f"""
                                        <p>Dear {self.crm_lead_id.user_id.name},</p>
                                           <p>
                                          The design review for enquiry <strong>{self.crm_lead_id.sequence_code} - {self.crm_lead_id.name}</strong> has been completed.
                                           </p> 
                                           Kindly proceed with creating the quotation for this enquiry.
                                              <p>
                                                If you require any additional documents or clarification, please let us know.
                                                </p>
                                              <p>
                                               Thank you for your support.
                                              </p>
                                              <p>
                                                   <a href="{record_url}"
                                                      style="
                                                          background-color:#0a6ebd;
                                                          color:#ffffff;
                                                          padding:8px 14px;
                                                          text-decoration:none;
                                                          border-radius:4px;
                                                          display:inline-block;
                                                      ">
                                                      View Enquiry
                                                   </a>
                                               </p>
                                               <p>
                                                   Best regards,<br/>
                                                   {self.env.user.name}
                                               </p>
                                        """
            subject = _(
                'Design Task Completed -  %s Awaiting Quotation Creation') % (
                          self.crm_lead_id.name)
            main_content = {
                'subject': subject,
                'author_id': self.env.user.partner_id.id,
                'body_html': body_html,
                'email_to': self.crm_lead_id.user_id.partner_id.email,
            }
            self.env['mail.mail'].sudo().create(main_content).send()


class InspectionAttachment(models.Model):
    _name = 'inspection.attachment'

    description = fields.Text(
        string="Title"
    )
    images = fields.Binary(
        string="Images"
    )
    task_id = fields.Many2one(
        'project.task',
        string='Task'
    )
    is_completed = fields.Boolean(
        string='Complete',
        default=False,
        related='task_id.is_completed'
    )

    def unlink(self):
        if self.is_completed:
            raise UserError(
                _("You do not have the access to delete records !!"))
        else:
            return super(InspectionAttachment, self).unlink()


class DesignAttachment(models.Model):
    _name = 'design.attachment'

    description = fields.Text(
        string="Title"
    )
    images = fields.Binary(
        string="Images"
    )
    task_id = fields.Many2one(
        'project.task',
        string='Task'
    )
    is_design_completed = fields.Boolean(
        string='Design Complete Task',
        default=False,
        related='task_id.is_design_completed'
    )

    def unlink(self):
        if self.is_design_completed:
            raise UserError(
                _("You do not have the access to delete records !!"))
        else:
            return super(DesignAttachment, self).unlink()
