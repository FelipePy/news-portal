from django import forms


class SearchJobForm(forms.Form):
    query = forms.CharField(
        label="Texto da busca",
        max_length=255,
        widget=forms.TextInput(attrs={"placeholder": "Ex.: el nino climate agriculture"}),
    )
    start_year = forms.IntegerField(label="Ano inicial", min_value=1900, max_value=2100)
    end_year = forms.IntegerField(label="Ano final", min_value=1900, max_value=2100, required=False)

    def clean(self):
        cleaned = super().clean()
        start_year = cleaned.get("start_year")
        end_year = cleaned.get("end_year") or start_year
        if start_year and end_year and end_year < start_year:
            raise forms.ValidationError("O ano final deve ser maior ou igual ao ano inicial.")
        cleaned["end_year"] = end_year
        return cleaned
