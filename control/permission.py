def request_permission(tech_name="Technician"):
    try:
        import clr
        clr.AddReference("System.Windows.Forms")
        from System.Windows.Forms import MessageBox, MessageBoxButtons, MessageBoxIcon, DialogResult
        result = MessageBox.Show(
            f"{tech_name} is requesting to view and control your screen.\n\nDo you allow this?",
            "Screen Control Permission",
            MessageBoxButtons.YesNo,
            MessageBoxIcon.Question
        )
        return result == DialogResult.Yes
    except:
        return False
