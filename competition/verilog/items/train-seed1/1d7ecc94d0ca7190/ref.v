module unit_c52704 (
    input clk,
    input clr,
    input ce,
    input ser_in,
    output reg [2:0] par_out
);
  always @(posedge clk) begin
    if (clr) par_out <= 3'd0;
    else if (ce) par_out <= {par_out[1:0], ser_in};
  end
endmodule
