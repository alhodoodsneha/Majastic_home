#############################################################################
#    Alhodood Technologies.
#    Copyright (C) 2024-TODAY Alhodood Technologies(<https://www.alhodood.com>)
#    Author: Alhodood Technologies(<https://www.alhodood.com>)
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


class CRMLead(models.Model):
    _inherit = 'crm.lead'

    assigned = fields.Boolean(
        string="Assigned",
        default=False
    )
    quotation_type = fields.Selection([
        ('no_action_taken', 'No Action Taken'),
        ('site_inspection', 'Site Inspection'),
        ('design_review', 'Design Review'),
        ('design_completed', 'Design Completed'),
        ('quote_submitted', 'Quote Submitted'),
        ('quotation_revised', 'Quotation Revised'),
        ('approved', 'Quotation Approved'), ('cancel', 'Cancel')
    ],
        default='no_action_taken',
        string="Quotation Type"
    )
    sequence_code = fields.Char(
        string="Sequence",
        tracking=True
    )

    job_name = fields.Char(
        string="Job Name",
        tracking=True
    )
    project_detail = fields.Text(
        string="Project Details",
        tracking=True
    )

    required_inspection = fields.Boolean(
        string="Required Inspection & Drawing",
        default=False,
        tracking=True
    )

    quote_created = fields.Boolean(
        string="Quote Created",
        default=False,
        tracking=True
    )

    drawing_completed = fields.Boolean(
        string="Drawing Completed",
        default=False,
        tracking=True
    )


    @api.model_create_multi
    def create(self, vals_list):
        res = super(CRMLead, self).create(vals_list)
        for rec in res:
            rec.sequence_code = self.env['ir.sequence'].next_by_code('crm.lead')
        return res

    def action_create_site_inspection(self):
        if not self.job_name:
            raise UserError(_("Please Add the job name"))
        inspection_manager = self.env['inspection.team.member'].search([('company_id','=',self.company_id.id)],
                                                                       limit=1)
        if not inspection_manager:
            raise UserError(_("Please Configure The Inspection Team !!"))
        if not self.date_deadline:
            raise UserError(_("Please Add closing date !!"))
        is_internal_pr = self.env['project.project'].search(
            [('is_internal', '=', True),
             ('company_id', '=', self.company_id.id)])
        if not is_internal_pr:
            is_internal_pr = self.env['project.project'].sudo().create({
                'name': "Internal Work",
                'user_id': inspection_manager.team_manager_id.id,
                'allow_timesheets': True,
                'is_internal': True,
                'date_start': fields.Date.today(),
                'date': self.date_deadline,
                'company_id': self.company_id.id
            })
        sequence_insp_task = self.env['ir.sequence'].next_by_code(
            'project.task.inspection')
        project_task = self.env['project.task'].sudo().create({
            'name': 'Inspection For - ' + self.job_name,
            'sequence_code': sequence_insp_task,
            'user_ids': [(6, 0, [inspection_manager.team_manager_id.id])],
            'partner_id': self.partner_id.id,
            'description': self.project_detail,
            'project_id': is_internal_pr.id,
            '_is_inspection_task': True,
            'date_deadline': self.date_deadline,
            'crm_lead_id': self.id,
            'company_id': self.company_id.id
        })
        self.write({
            'assigned': True,
            'quotation_type': 'site_inspection',
        })

    def action_sale_quotations_new(self):
        if self.required_inspection:
            if not self.assigned:
                raise UserError(_("Please Assign Inspection Work !!"))
            if not self.drawing_completed:
                raise UserError(_("Please Create Quotation After Complete Drawing Work !!"))
        res = super(CRMLead, self).action_sale_quotations_new()
        self.quotation_type = 'quote_submitted'
        self.quote_created =True
        return res

    def action_open_related_inspection_task(self):
        return {
            'name': 'Inspection Task',
            'view_type': 'list',
            'view_mode': 'list,form',
            'res_model': 'project.task',
            'domain': [('crm_lead_id', '=', self.id),('_is_inspection_task','=',True)],
            'type': 'ir.actions.act_window',
            'context': {'default_crm_lead_id': self.id,'delete': False,
                        }
        }

    def action_related_design_task(self):
        return {
            'name': 'Design Task',
            'view_type': 'list',
            'view_mode': 'list,form',
            'res_model': 'project.task',
            'domain': [('crm_lead_id', '=', self.id),('_is_design_task','=',True)],
            'type': 'ir.actions.act_window',
            'context': {'default_crm_lead_id': self.id,'delete': False,
                        }
        }

    def _prepare_opportunity_quotation_context(self):
        """ Prepares the context for a new quotation (sale.order) by sharing the values of common fields """
        self.ensure_one()
        quotation_context = {
            'default_opportunity_id': self.id,
            'default_ins_crm_id': self.id,
            'default_partner_id': self.partner_id.id,
            'default_campaign_id': self.campaign_id.id,
            'default_medium_id': self.medium_id.id,
            'default_origin': self.name,
            'default_source_id': self.source_id.id,
            'default_company_id': self.company_id.id or self.env.company.id,
            'default_tag_ids': [(6, 0, self.tag_ids.ids)]
        }
        if self.team_id:
            quotation_context['default_team_id'] = self.team_id.id
        if self.user_id:
            quotation_context['default_user_id'] = self.user_id.id
        return quotation_context