module engine_ad9588 (
    input clk,
    input rst_n,
    input a,
    output [2:0] q
);
  reg [1:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 2'd0;
    else
      case (st)
        2'd0: case (a) 1'd0: st <= 2'd2; 1'd1: st <= 2'd2; endcase
        2'd1: case (a) 1'd0: st <= 2'd0; 1'd1: st <= 2'd0; endcase
        2'd2: case (a) 1'd0: st <= 2'd2; 1'd1: st <= 2'd1; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 3'd7;
      2'd1: o = 3'd6;
      2'd2: o = 3'd4;
      default: o = 3'd0;
    endcase
  end
  assign q = o;
endmodule
