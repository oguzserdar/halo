module path_43abe9 (
    input clk,
    input clr,
    input wr,
    input ce,
    input [4:0] par_in,
    output q
);
  reg [4:0] r;
  always @(posedge clk) begin
    if (clr) r <= 5'd0;
    else if (wr) r <= par_in;
    else if (ce) r <= {r[3:0], 1'b0};
  end
  assign q = r[4];
endmodule
