module cell_573627 (
    input clk,
    input clr_n,
    input ce,
    input ser_in,
    output reg [4:0] par_out
);
  always @(posedge clk) begin
    if (!clr_n) par_out <= 5'd0;
    else if (ce) par_out <= {par_out[3:0], ser_in};
  end
endmodule
