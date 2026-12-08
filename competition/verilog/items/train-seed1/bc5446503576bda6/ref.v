module engine_5473e0 (
    input clk,
    input clr_n,
    input wr,
    input ce,
    input [5:0] par_in,
    output q
);
  reg [5:0] r;
  always @(posedge clk) begin
    if (!clr_n) r <= 6'd0;
    else if (wr) r <= par_in;
    else if (ce) r <= {1'b0, r[5:1]};
  end
  assign q = r[0];
endmodule
